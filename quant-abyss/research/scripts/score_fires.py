"""Build a weighted score on top of a fires parquet, rank, and measure precision by quantile.

Run with:
    python -m research.scripts.score_fires --input research/outputs/scans/iter1_2026-04-15_2026-04-18_*.parquet
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


# Default scoring weights — distilled from the iter3 discriminator analysis where
# quality metrics had positive effect inside the rank-tight cohort. These are
# HYPOTHESES, not learned weights. Step toward a real scorer.
DEFAULT_WEIGHTS: dict[str, float] = {
    "consec_green":       0.40,
    "body_dom_24b":       0.20,
    "er_24b":             0.20,
    "reg_r2_24b":         0.15,
    "bull_share_12b":     0.15,
    "body_dom_12b":       0.15,
    "z_displacement_24b": 0.10,
    "reg_slope_atr_24b":  0.10,
    "pos_in_range_24h":   0.10,
    # Negative-effect features (overheating proxies) — small negative weight
    "buy_pressure":      -0.05,
    "buy_pressure_24h":  -0.05,
}


def quantile_standardize(series: pd.Series) -> pd.Series:
    """Map values to [0, 1] using empirical quantile rank.

    More robust than z-score for fat-tailed features.
    """
    return series.rank(pct=True).fillna(0.5)


def compute_score(
    fires: pd.DataFrame,
    weights: dict[str, float] = None,
) -> pd.Series:
    """Compute a weighted score using quantile-standardized features."""
    if weights is None:
        weights = DEFAULT_WEIGHTS
    score = pd.Series(0.0, index=fires.index)
    total_abs_weight = 0.0
    used = []
    missing = []
    for col, w in weights.items():
        if col not in fires.columns:
            missing.append(col)
            continue
        standardized = quantile_standardize(fires[col])
        # For negative weights, invert so high-value -> low standardized
        score = score + w * standardized
        total_abs_weight += abs(w)
        used.append((col, w))
    if missing:
        print(f"[score] missing columns: {missing}")
    if total_abs_weight > 0:
        score = score / total_abs_weight
    return score


def report_by_quantile(
    fires: pd.DataFrame,
    rally_thresholds: tuple[float, ...] = (0.05, 0.10, 0.20, 0.50, 1.00),
    n_buckets: int = 5,
) -> None:
    """Show precision at each rally threshold, broken down by score quantile bucket.

    Top bucket = highest score. If the scorer adds signal, the top bucket should
    have higher precision than the bottom bucket.
    """
    n = len(fires)
    if n == 0:
        return
    quantile_edges = np.linspace(0, 1, n_buckets + 1)
    score_quantiles = fires["score"].rank(pct=True)
    bucket_labels = []
    for i in range(n_buckets):
        lo = quantile_edges[i]
        hi = quantile_edges[i + 1]
        mask = (score_quantiles >= lo) & (score_quantiles <= hi)
        if i == 0:
            mask = (score_quantiles > -0.01) & (score_quantiles <= hi)
        bucket = fires[mask]
        row = {
            "bucket": f"Q{i+1} ({int(lo*100)}-{int(hi*100)}%)",
            "n": int(len(bucket)),
            "mean_score": float(bucket["score"].mean()) if not bucket.empty else np.nan,
            "median_fwd_max_pct": float(bucket["fwd_max_pct"].median()) if not bucket.empty else np.nan,
            "mean_fwd_max_pct": float(bucket["fwd_max_pct"].mean()) if not bucket.empty else np.nan,
            "median_fwd_min_pct": float(bucket["fwd_min_pct"].median()) if not bucket.empty else np.nan,
        }
        for thr in rally_thresholds:
            hit = (bucket["fwd_max_pct"] >= thr).sum()
            row[f"prec_{int(thr*100):03d}"] = 100.0 * hit / max(1, len(bucket))
        bucket_labels.append(row)
    print()
    print("[score quantile buckets]   (Q5 = top 20% of scores; Q1 = bottom 20%)")
    df = pd.DataFrame(bucket_labels)
    print(df.to_string(index=False, float_format=lambda v: f"{v:.2f}" if isinstance(v, float) else str(v)))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True, help="path to fires parquet")
    p.add_argument("--output", type=Path, default=None)
    args = p.parse_args()

    fires = pd.read_parquet(args.input)
    print(f"[score] loaded {args.input}  n_rows={len(fires):,}")

    score = compute_score(fires)
    fires = fires.copy()
    fires["score"] = score

    # Top-30 fires by score
    print()
    print(f"[top 30 fires by score]")
    show_cols = [
        "symbol", "open_time", "score", "gainer_rank", "price_change_pct_24h",
        "consec_green", "body_dom_24b", "er_24b", "reg_r2_12b",
        "fwd_max_pct", "fwd_min_pct", "fwd_max_bars",
    ]
    show_cols = [c for c in show_cols if c in fires.columns]
    top30 = fires.sort_values("score", ascending=False).head(30)[show_cols]
    print(top30.to_string(index=False, float_format=lambda v: f"{v:+.3f}" if isinstance(v, float) else str(v)))

    # Bottom-10 fires by score (for contrast)
    print()
    print(f"[bottom 10 fires by score]")
    bot = fires.sort_values("score", ascending=True).head(10)[show_cols]
    print(bot.to_string(index=False, float_format=lambda v: f"{v:+.3f}" if isinstance(v, float) else str(v)))

    report_by_quantile(fires)

    if args.output is None:
        args.output = args.input.with_name(args.input.stem + "_scored.parquet")
    fires.to_parquet(args.output)
    print(f"\n[score] wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
