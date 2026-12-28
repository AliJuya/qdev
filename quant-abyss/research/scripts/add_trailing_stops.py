"""Add trailing-stop exit analysis to existing signal_analysis frames.

Run with:
    python -m research.scripts.add_trailing_stops --dates 2026-02-07 2026-04-16
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from research.phase2.signals import (
    add_trailing_stop_realizations,
    trailing_stop_aggregate,
)


def _format_pct(v) -> str:
    if pd.isna(v):
        return "-"
    return f"{v*100:+.1f}"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dates", nargs="+", required=True)
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/days"))
    p.add_argument("--stops", nargs="+", type=float, default=[0.05, 0.10, 0.15])
    p.add_argument("--max-hold-bars", type=int, default=288)
    args = p.parse_args()

    stops = tuple(args.stops)

    for date in args.dates:
        day_dir = args.output_root / date
        feat_path = day_dir / "features.parquet"
        ana_path = day_dir / "signal_analysis.parquet"
        if not feat_path.exists() or not ana_path.exists():
            print(f"[trail] {date}: missing inputs; skipping")
            continue

        print(f"[trail] {date}: loading...")
        features = pd.read_parquet(feat_path)
        analysis = pd.read_parquet(ana_path)

        t0 = time.perf_counter()
        out = add_trailing_stop_realizations(
            analysis, features, stop_pcts=stops, max_hold_bars=args.max_hold_bars
        )
        elapsed = time.perf_counter() - t0
        out.to_parquet(day_dir / "signal_analysis_with_trails.parquet")
        print(f"[trail] {date}: realized exits computed in {elapsed:.1f}s, n_rows={len(out):,}")

        agg = trailing_stop_aggregate(out, stop_pcts=stops)
        agg.to_csv(day_dir / "trail_aggregate.csv", index=False)
        print(f"[trail] {date}: aggregate saved")

        # Print compact table
        print()
        print(f"=== {date} : trailing-stop captured (medians) ===")
        # Sort by trail_10_median descending
        show = agg.sort_values("trail_10_median", ascending=False).copy()
        cols = ["signal", "n_fired"]
        for s in stops:
            label = f"trail_{int(round(s * 100)):02d}"
            cols.extend([
                f"{label}_median",
                f"{label}_p25",
                f"{label}_win_rate",
                f"{label}_stop_rate",
            ])
        view = show[cols].head(20).copy()
        for c in view.columns:
            if "median" in c or "p25" in c or "rate" in c:
                view[c] = view[c].apply(_format_pct)
        print(view.to_string(index=False))
        print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
