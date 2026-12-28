"""Generic iteration runner with arbitrary filters.

Run with:
    python -m research.scripts.iter3_custom --start 2026-04-15 --end 2026-04-18 ...
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.scan_universe import FilterSpec, scan_range
from research.scripts.iter0_baseline import FEAT_COLS, discriminating_features, report


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--min-r2", type=float, default=0.45)
    p.add_argument("--min-slope-atr", type=float, default=0.0)
    p.add_argument("--max-rank", type=int, default=30)
    p.add_argument("--min-pct-24h", type=float, default=0.05)
    p.add_argument("--max-pct-24h", type=float, default=0.25)
    p.add_argument("--min-pos-in-range", type=float, default=0.5)
    p.add_argument("--min-consec-green", type=int, default=0)
    p.add_argument("--min-body-dom-24b", type=float, default=-1.0)
    p.add_argument("--min-er-24b", type=float, default=0.0)
    p.add_argument("--same-leg-gap", type=int, default=24)
    p.add_argument("--rally-threshold", type=float, default=0.20)
    p.add_argument("--label", default="iter3")
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/scans"))
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")

    filters = [
        FilterSpec(name="r2_min", column="reg_r2_12b", op="ge", threshold=args.min_r2),
        FilterSpec(name="slope_positive", column="reg_slope_atr_12b", op="gt", threshold=args.min_slope_atr),
        FilterSpec(name="max_rank", column="gainer_rank", op="le", threshold=float(args.max_rank)),
        FilterSpec(name="pct_24h_range", column="price_change_pct_24h", op="between",
                   threshold=(args.min_pct_24h, args.max_pct_24h)),
        FilterSpec(name="pos_in_range", column="pos_in_range_24h", op="ge", threshold=args.min_pos_in_range),
    ]
    if args.min_consec_green > 0:
        filters.append(FilterSpec(name="min_consec_green", column="consec_green",
                                  op="ge", threshold=float(args.min_consec_green)))
    if args.min_body_dom_24b > -1.0:
        filters.append(FilterSpec(name="min_body_dom_24b", column="body_dom_24b",
                                  op="ge", threshold=args.min_body_dom_24b))
    if args.min_er_24b > 0.0:
        filters.append(FilterSpec(name="min_er_24b", column="er_24b",
                                  op="ge", threshold=args.min_er_24b))

    print(f"[{args.label}] range=[{args.start}, {args.end})  same_leg_gap={args.same_leg_gap}")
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
    print(f"\n[{args.label}] total fires={len(fires):,}  elapsed={elapsed/60:.1f} min")

    args.output_root.mkdir(parents=True, exist_ok=True)
    label = (
        f"r2_{int(args.min_r2*100):03d}_slope_{int(args.min_slope_atr*100):+03d}"
        f"_rank{args.max_rank}_pct{int(args.min_pct_24h*100):02d}_{int(args.max_pct_24h*100):02d}"
        f"_pir{int(args.min_pos_in_range*100):02d}_gap{args.same_leg_gap}"
    )
    out_path = args.output_root / f"{args.label}_{args.start}_{args.end}_{label}.parquet"
    fires.to_parquet(out_path)
    print(f"[{args.label}] wrote {out_path}")

    report(fires)
    discriminating_features(fires, rally_threshold=args.rally_threshold)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
