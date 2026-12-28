"""Run the full phase-2 pipeline on one picked UTC day.

Run with:
    python -m research.scripts.run_day --date 2026-02-07
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.pipeline import run_day_pipeline


def _fmt_pct(v) -> str:
    if pd.isna(v):
        return "-"
    return f"{v*100:+.1f}%"


def _fmt_money(v) -> str:
    if pd.isna(v):
        return "-"
    if v >= 1e9:
        return f"{v/1e9:.1f}B"
    if v >= 1e6:
        return f"{v/1e6:.1f}M"
    if v >= 1e3:
        return f"{v/1e3:.1f}K"
    return f"{v:.0f}"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--date", required=True)
    p.add_argument("--rally-pct", type=float, default=0.20)
    p.add_argument("--universe", default="historical_download")
    p.add_argument("--save-features", action="store_true", default=True)
    p.add_argument("--no-save-features", dest="save_features", action="store_false")
    p.add_argument("--output-root", type=Path, default=Path("research/outputs/days"))
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")
    print(f"[run_day] date={args.date} rally_pct={args.rally_pct:.0%} universe={args.universe}")

    t0 = time.perf_counter()
    result = run_day_pipeline(
        api,
        date=args.date,
        output_root=args.output_root,
        rally_threshold=args.rally_pct,
        universe_name=args.universe,
        save_features=args.save_features,
    )
    elapsed = time.perf_counter() - t0
    print(f"[run_day] pipeline done in {elapsed:.1f}s")
    print(f"[run_day] outputs at {result.output_dir}")

    # ----- Day-level summary -----
    print()
    cov = result.load.coverage
    print(
        f"[universe]  requested={len(cov)}  traded_on_day={cov['traded_on_day'].sum()}  "
        f"full_preroll={cov['has_full_preroll'].sum()}"
    )

    events = result.events
    if events.empty:
        print("[events] none detected")
        return 0

    print(f"[events] detected={len(events)}")
    print()
    print("[events by cleanliness]")
    print(events["label_cleanliness"].value_counts().to_string())
    print()
    print("[events by shape]")
    print(events["label_shape"].value_counts().to_string())
    print()
    print("[events by novelty]")
    print(events["label_novelty"].value_counts().to_string())
    print()
    print("[events by liquidity decile at anchor]")
    print(events["liquidity_decile_at_anchor"].value_counts().sort_index().to_string())

    # ----- Top 25 events -----
    print()
    print("[top 25 events by peak return]")
    cols = [
        "symbol",
        "anchor_time",
        "peak_time",
        "peak_return_pct",
        "time_to_peak_min",
        "retrace_6h_pct",
        "retrace_24h_pct",
        "label_cleanliness",
        "label_novelty",
        "liquidity_decile_at_anchor",
        "gainer_rank_at_anchor",
        "gainer_rank_at_peak",
        "rank_velocity_1h_at_anchor",
        "quote_volume_24h_at_anchor",
    ]
    show = events[cols].head(25).copy()
    show["peak_return_pct"] = (show["peak_return_pct"] * 100).round(1)
    show["retrace_6h_pct"] = (show["retrace_6h_pct"] * 100).round(0)
    show["retrace_24h_pct"] = (show["retrace_24h_pct"] * 100).round(0)
    show["quote_volume_24h_at_anchor"] = show["quote_volume_24h_at_anchor"].apply(_fmt_money)
    print(show.to_string(index=False))

    # ----- Signal aggregate -----
    print()
    print("[signal aggregate sorted by median captured return]")
    agg = result.signal_aggregate
    if agg.empty:
        print("  (no fired signals)")
    else:
        view = agg.copy()
        for col in ["median_captured_pct", "p25_captured_pct", "p75_captured_pct",
                    "median_mae_pct", "p25_mae_pct", "fire_rate", "before_anchor_rate"]:
            if col in view.columns:
                view[col] = (view[col] * 100).round(1)
        for col in ["median_lead_min", "p25_lead_min", "p75_lead_min"]:
            if col in view.columns:
                view[col] = view[col].round(0)
        cols_show = [
            "signal", "n_fired", "fire_rate", "before_anchor_rate",
            "median_lead_min", "median_captured_pct", "p25_captured_pct",
            "median_mae_pct", "p25_mae_pct",
        ]
        cols_show = [c for c in cols_show if c in view.columns]
        print(view[cols_show].to_string(index=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
