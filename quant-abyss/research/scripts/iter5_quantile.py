"""Iteration 5: quantile-relative filters for the within-asset features.

Replaces absolute thresholds on r2/body_dom/etc with quantile-relative ones.
The cross-asset filters (rank, pct_24h) stay absolute because they're
already in regime-agnostic units.

Run with:
    python -m research.scripts.iter5_quantile --start 2026-04-15 --end 2026-04-18
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.scan_universe import FilterSpec, scan_range
from research.scripts.iter0_baseline import FEAT_COLS, discriminating_features, report


# Extend FEAT_COLS to include quantile features for fires output
QUANTILE_FEAT_COLS = FEAT_COLS + [
    "reg_r2_12b_q", "reg_r2_24b_q",
    "reg_slope_atr_12b_q", "reg_slope_atr_24b_q",
    "body_dom_12b_q", "body_dom_24b_q",
    "er_12b_q", "er_24b_q",
    "bull_share_12b_q",
    "z_displacement_12b_q", "z_displacement_24b_q",
    "pos_in_range_24h_q",
    "atr_compression_24b_q",
]


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--max-rank", type=int, default=30)
    p.add_argument("--min-pct-24h", type=float, default=0.05)
    p.add_argument("--max-pct-24h", type=float, default=0.25)
    # Quantile thresholds — same level applied to multiple features
    p.add_argument("--min-r2-q", type=float, default=0.75,
                   help="r2 must be in top (1 - min_r2_q) of symbol's own history")
    p.add_argument("--min-body-dom-q", type=float, default=0.50)
    p.add_argument("--min-er-q", type=float, default=0.50)
    p.add_argument("--min-slope-q", type=float, default=0.50)
    p.add_argument("--min-pos-in-range-q", type=float, default=0.5)
    p.add_argument("--min-consec-green", type=int, default=2)
    p.add_argument("--same-leg-gap", type=int, default=24)
    p.add_argument("--rally-threshold", type=float, default=0.20)
    p.add_argument("--label", default="iter5")
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/scans"))
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")

    filters = [
        # Cross-asset filters (already regime-stable)
        FilterSpec(name="max_rank", column="gainer_rank", op="le", threshold=float(args.max_rank)),
        FilterSpec(name="pct_24h_range", column="price_change_pct_24h", op="between",
                   threshold=(args.min_pct_24h, args.max_pct_24h)),
        # Quantile-relative within-asset filters
        FilterSpec(name="r2_12b_q", column="reg_r2_12b_q", op="ge", threshold=args.min_r2_q),
        FilterSpec(name="slope_12b_q", column="reg_slope_atr_12b_q", op="ge", threshold=args.min_slope_q),
        FilterSpec(name="body_dom_24b_q", column="body_dom_24b_q", op="ge", threshold=args.min_body_dom_q),
        FilterSpec(name="er_24b_q", column="er_24b_q", op="ge", threshold=args.min_er_q),
        FilterSpec(name="pos_in_range_24h_q", column="pos_in_range_24h_q", op="ge",
                   threshold=args.min_pos_in_range_q),
        FilterSpec(name="min_consec_green", column="consec_green", op="ge",
                   threshold=float(args.min_consec_green)),
    ]

    print(f"[{args.label}] range=[{args.start}, {args.end})  same_leg_gap={args.same_leg_gap}")
    for f in filters:
        print(f"  - {f.name}: {f.column} {f.op} {f.threshold}")

    t0 = time.perf_counter()
    fires = scan_range(
        api,
        start=args.start, end=args.end,
        filters=filters,
        same_leg_gap_bars=args.same_leg_gap,
        feat_cols_for_fires=QUANTILE_FEAT_COLS,
    )
    elapsed = time.perf_counter() - t0
    print(f"\n[{args.label}] total fires={len(fires):,}  elapsed={elapsed/60:.1f} min")

    args.output_root.mkdir(parents=True, exist_ok=True)
    label = (
        f"rank{args.max_rank}_pct{int(args.min_pct_24h*100):02d}_{int(args.max_pct_24h*100):02d}"
        f"_r2q{int(args.min_r2_q*100):02d}_bdq{int(args.min_body_dom_q*100):02d}"
        f"_erq{int(args.min_er_q*100):02d}_pirq{int(args.min_pos_in_range_q*100):02d}"
        f"_cg{args.min_consec_green}_gap{args.same_leg_gap}"
    )
    out_path = args.output_root / f"{args.label}_{args.start}_{args.end}_{label}.parquet"
    fires.to_parquet(out_path)
    print(f"[{args.label}] wrote {out_path}")

    report(fires)
    discriminating_features(fires, rally_threshold=args.rally_threshold)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
