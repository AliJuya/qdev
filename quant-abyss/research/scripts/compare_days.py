"""Compare signal aggregates across two or more days side by side.

Run with:
    python -m research.scripts.compare_days --dates 2026-02-07 2026-04-16
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dates", nargs="+", required=True)
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/days"))
    p.add_argument("--output", type=Path, default=None)
    args = p.parse_args()

    frames = []
    for d in args.dates:
        path = args.output_root / d / "signal_aggregate.csv"
        if not path.exists():
            print(f"[compare] missing {path}; skipping")
            continue
        df = pd.read_csv(path)
        df["date"] = d
        frames.append(df)

    if not frames:
        print("[compare] no inputs found")
        return 1

    long_df = pd.concat(frames, ignore_index=True)

    # Pivot for side-by-side captured / mae
    pivot = long_df.pivot_table(
        index="signal",
        columns="date",
        values=["fire_rate", "before_anchor_rate", "median_captured_pct", "median_mae_pct"],
        aggfunc="first",
    )
    pivot.columns = [f"{m}_{d}" for m, d in pivot.columns]

    # Cross-regime stability score: how consistent is the signal across days?
    # Lower stddev of MAE across days = more stable.
    if len(args.dates) >= 2:
        mae_cols = [f"median_mae_pct_{d}" for d in args.dates if f"median_mae_pct_{d}" in pivot.columns]
        cap_cols = [f"median_captured_pct_{d}" for d in args.dates if f"median_captured_pct_{d}" in pivot.columns]
        fire_cols = [f"fire_rate_{d}" for d in args.dates if f"fire_rate_{d}" in pivot.columns]
        pivot["mae_min_across_days"] = pivot[mae_cols].min(axis=1)
        pivot["mae_max_across_days"] = pivot[mae_cols].max(axis=1)
        pivot["mae_spread_across_days"] = pivot["mae_max_across_days"] - pivot["mae_min_across_days"]
        pivot["captured_min_across_days"] = pivot[cap_cols].min(axis=1)
        pivot["captured_max_across_days"] = pivot[cap_cols].max(axis=1)
        pivot["fire_min_across_days"] = pivot[fire_cols].min(axis=1)
        pivot["fire_max_across_days"] = pivot[fire_cols].max(axis=1)

    # Sort: most-stable MAE first (smallest spread, also keep MAE not too bad)
    if "mae_spread_across_days" in pivot.columns:
        sort_key = pivot["mae_spread_across_days"].abs().fillna(1e9) + 0.5 * (
            pivot["mae_max_across_days"].abs().fillna(1e9)
        )
        pivot = pivot.assign(_sort=sort_key).sort_values("_sort").drop(columns="_sort")

    pivot = pivot.reset_index()

    if args.output is None:
        out_dir = args.output_root.parent / "comparisons"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"signals_{'_vs_'.join(args.dates)}.csv"
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        out_path = args.output
    pivot.to_csv(out_path, index=False)
    print(f"[compare] wrote {out_path}")

    # Print top-15 most-stable signals
    print()
    print("=== Most cross-regime-stable signals (smallest MAE spread, manageable MAE) ===")
    cols_to_show = ["signal"]
    for d in args.dates:
        cols_to_show.extend([
            f"fire_rate_{d}", f"before_anchor_rate_{d}",
            f"median_captured_pct_{d}", f"median_mae_pct_{d}"
        ])
    if "mae_spread_across_days" in pivot.columns:
        cols_to_show.append("mae_spread_across_days")
    cols_avail = [c for c in cols_to_show if c in pivot.columns]
    print(pivot[cols_avail].head(15).to_string(index=False, float_format=lambda v: f"{v:.1f}"))

    print()
    print("=== Bottom-10 (most regime-sensitive signals) ===")
    print(pivot[cols_avail].tail(10).to_string(index=False, float_format=lambda v: f"{v:.1f}"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
