"""Iteration 0: baseline filter — positive regression slope + r2 >= 0.45.

This is the user's proposed starting point. Scans the full universe over a date
range, applies the baseline filter, measures forward 24h max return per fire,
and reports precision/recall stats.

Run with:
    python -m research.scripts.iter0_baseline --start 2026-04-01 --end 2026-04-08
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.scan_universe import (
    FilterSpec,
    baseline_regression_filters,
    scan_range,
)


# Features to retain in the fires frame for downstream analysis
FEAT_COLS = [
    # The filters themselves
    "reg_r2_12b", "reg_slope_atr_12b", "reg_r2_24b", "reg_slope_atr_24b",
    # Body-quality
    "er_12b", "er_24b",
    "body_dom_12b", "body_dom_24b",
    "bull_share_12b",
    "body_energy_atr_12b",
    # Z-displacement
    "z_displacement_12b", "z_displacement_24b",
    # Volume / participation
    "volume_z_72h", "volume_z_6h",
    "count_z_72h",
    "ats_usd_z_72h",
    "quote_volume_z_72h",
    # Buy pressure
    "buy_pressure", "bp_excess_z_72h",
    # ATR / compression
    "atr_14",
    "atr_compression_24b",
    "breakout_above_compression",
    # Range / body
    "range_pct_z_72h",
    # Trajectory
    "consec_green",
    # 24h state
    "price_change_pct_24h", "quote_volume_24h",
    "buy_pressure_24h", "pos_in_range_24h",
    # Cross-sectional rank
    "gainer_rank", "universe_rankable", "rank_pct",
    "rank_velocity_15m", "rank_velocity_1h",
]


def report(fires: pd.DataFrame, *, rally_thresholds: tuple[float, ...] = (0.05, 0.10, 0.20, 0.50, 1.00)) -> None:
    if fires.empty:
        print("[iter0] no fires"); return
    n = len(fires)
    print(f"\n[fires] total = {n:,}")
    print(f"[fires] unique symbols fired = {fires['symbol'].nunique():,}")

    # Precision at multiple forward-24h thresholds
    print(f"\n[precision] of fires followed by fwd_max_pct >= threshold")
    rows = []
    for thr in rally_thresholds:
        hit = (fires["fwd_max_pct"] >= thr).sum()
        rows.append({
            "threshold": f"+{int(thr*100):d}%",
            "hits": int(hit),
            "n": n,
            "precision_pct": 100.0 * hit / n,
        })
    print(pd.DataFrame(rows).to_string(index=False))

    # Summary of fwd_max_pct distribution
    print(f"\n[fwd_max_pct distribution]")
    print(fires["fwd_max_pct"].describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99]).to_string())

    # Quartile bands
    print(f"\n[fwd_max_pct] bucket counts (24h forward max return from fire close):")
    bands = [
        ("<= -10%", fires["fwd_max_pct"] <= -0.10),
        ("(-10%, 0%]", (fires["fwd_max_pct"] > -0.10) & (fires["fwd_max_pct"] <= 0)),
        ("(0%, +5%]", (fires["fwd_max_pct"] > 0) & (fires["fwd_max_pct"] <= 0.05)),
        ("(+5%, +10%]", (fires["fwd_max_pct"] > 0.05) & (fires["fwd_max_pct"] <= 0.10)),
        ("(+10%, +20%]", (fires["fwd_max_pct"] > 0.10) & (fires["fwd_max_pct"] <= 0.20)),
        ("(+20%, +50%]", (fires["fwd_max_pct"] > 0.20) & (fires["fwd_max_pct"] <= 0.50)),
        ("(+50%, +100%]", (fires["fwd_max_pct"] > 0.50) & (fires["fwd_max_pct"] <= 1.00)),
        ("> +100%", fires["fwd_max_pct"] > 1.00),
    ]
    rows = [{"band": b, "count": int(m.sum()), "pct": f"{100.0*m.mean():.1f}%"} for b, m in bands]
    print(pd.DataFrame(rows).to_string(index=False))


def discriminating_features(fires: pd.DataFrame, *, rally_threshold: float = 0.20) -> None:
    """For each feature, compare median value on HITS (rally followed) vs MISSES (no rally).

    Shows which features differentiate hits from misses — these are candidates
    for the next filter in the chain.
    """
    if fires.empty:
        return
    fires = fires.copy()
    fires["is_hit"] = (fires["fwd_max_pct"] >= rally_threshold)
    hits = fires[fires["is_hit"]]
    misses = fires[~fires["is_hit"]]
    if hits.empty or misses.empty:
        print(f"\n[discriminator] hits={len(hits)} misses={len(misses)}; need both populations")
        return

    feat_candidates = [c for c in FEAT_COLS if c in fires.columns]
    rows = []
    for col in feat_candidates:
        h = hits[col].dropna()
        m = misses[col].dropna()
        if h.empty or m.empty:
            continue
        h_med, m_med = float(h.median()), float(m.median())
        # Effect size: Cohen's d-ish (median diff over pooled IQR)
        h_iqr = float(h.quantile(0.75) - h.quantile(0.25))
        m_iqr = float(m.quantile(0.75) - m.quantile(0.25))
        pooled = (h_iqr + m_iqr) / 2.0
        effect = (h_med - m_med) / pooled if pooled > 0 else np.nan
        rows.append({
            "feature": col,
            "hit_median": h_med,
            "miss_median": m_med,
            "delta": h_med - m_med,
            "hit_p25": float(h.quantile(0.25)),
            "hit_p75": float(h.quantile(0.75)),
            "miss_p25": float(m.quantile(0.25)),
            "miss_p75": float(m.quantile(0.75)),
            "effect": effect,
        })
    out = pd.DataFrame(rows)
    out["abs_effect"] = out["effect"].abs()
    out = out.sort_values("abs_effect", ascending=False)
    print(f"\n[discriminator] features ranked by |effect size| (hit_med - miss_med / pooled IQR)")
    print(f"[discriminator] hits (rally >= {rally_threshold:.0%}): {len(hits):,}   misses: {len(misses):,}")
    print(out.head(25).to_string(index=False, float_format=lambda v: f"{v:+.3f}" if isinstance(v, float) else str(v)))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--min-r2", type=float, default=0.45)
    p.add_argument("--min-slope-atr", type=float, default=0.0)
    p.add_argument("--same-leg-gap", type=int, default=24, help="bars between consecutive fires per symbol")
    p.add_argument("--rally-threshold", type=float, default=0.20)
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/scans"))
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")
    filters = baseline_regression_filters(min_r2=args.min_r2, min_slope_atr=args.min_slope_atr)

    print(f"[iter0] range=[{args.start}, {args.end}) min_r2={args.min_r2} min_slope_atr={args.min_slope_atr} "
          f"same_leg_gap={args.same_leg_gap} bars")
    print(f"[iter0] filters: " + ", ".join(f"{f.name}={f.column} {f.op} {f.threshold}" for f in filters))

    t0 = time.perf_counter()
    fires = scan_range(
        api,
        start=args.start, end=args.end,
        filters=filters,
        same_leg_gap_bars=args.same_leg_gap,
        feat_cols_for_fires=FEAT_COLS,
    )
    elapsed = time.perf_counter() - t0
    print(f"\n[iter0] total fires={len(fires):,}  elapsed={elapsed/60:.1f} min")

    # Save
    args.output_root.mkdir(parents=True, exist_ok=True)
    label = f"r2_{int(args.min_r2*100):03d}_slope_{int(args.min_slope_atr*100):+03d}_gap_{args.same_leg_gap}"
    out_path = args.output_root / f"iter0_{args.start}_{args.end}_{label}.parquet"
    fires.to_parquet(out_path)
    print(f"[iter0] wrote {out_path}")

    report(fires)
    discriminating_features(fires, rally_threshold=args.rally_threshold)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
