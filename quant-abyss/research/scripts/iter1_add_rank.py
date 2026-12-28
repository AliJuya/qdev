"""Iteration 1: baseline + gainer_rank <= X + price_change_pct_24h >= Y.

Adds the two strongest discriminators from iter0 to the filter chain.
Run with:
    python -m research.scripts.iter1_add_rank --start 2026-04-15 --end 2026-04-18 --max-rank 100 --min-pct-24h 0.03
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.scan_universe import FilterSpec, baseline_regression_filters, scan_range
from research.scripts.iter0_baseline import FEAT_COLS, discriminating_features, report


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--min-r2", type=float, default=0.45)
    p.add_argument("--min-slope-atr", type=float, default=0.0)
    p.add_argument("--max-rank", type=int, default=100)
    p.add_argument("--min-pct-24h", type=float, default=0.03)
    p.add_argument("--same-leg-gap", type=int, default=24)
    p.add_argument("--rally-threshold", type=float, default=0.20)
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/scans"))
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")
    filters = baseline_regression_filters(min_r2=args.min_r2, min_slope_atr=args.min_slope_atr)
    filters.append(FilterSpec(name="max_rank", column="gainer_rank", op="le", threshold=float(args.max_rank)))
    filters.append(FilterSpec(name="min_pct_24h", column="price_change_pct_24h", op="ge", threshold=args.min_pct_24h))

    print(f"[iter1] range=[{args.start}, {args.end})  min_r2={args.min_r2}  min_slope_atr={args.min_slope_atr}")
    print(f"[iter1] max_rank={args.max_rank}  min_pct_24h={args.min_pct_24h}  same_leg_gap={args.same_leg_gap}")
    for f in filters:
        print(f"  - {f.name}: {f.column} {f.op} {f.threshold}")

    t0 = time.perf_counter()
    fires = scan_range(
        api,
        start=args.start, end=args.end,
        filters=filters,
        same_leg_gap_bars=args.same_leg_gap,
        feat_cols_for_fires=FEAT_COLS,
    )
    elapsed = time.perf_counter() - t0
    print(f"\n[iter1] total fires={len(fires):,}  elapsed={elapsed/60:.1f} min")

    args.output_root.mkdir(parents=True, exist_ok=True)
    label = (
        f"r2_{int(args.min_r2*100):03d}_slope_{int(args.min_slope_atr*100):+03d}"
        f"_rank{args.max_rank}_pct{int(args.min_pct_24h*100):02d}_gap{args.same_leg_gap}"
    )
    out_path = args.output_root / f"iter1_{args.start}_{args.end}_{label}.parquet"
    fires.to_parquet(out_path)
    print(f"[iter1] wrote {out_path}")

    report(fires)
    discriminating_features(fires, rally_threshold=args.rally_threshold)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
