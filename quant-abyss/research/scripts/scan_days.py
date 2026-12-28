"""Scan a range of UTC days and surface candidate days for manual selection.

Run with:
    python -m research.scripts.scan_days --start 2026-03-15 --end 2026-05-01
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.daycurate import DayCurateConfig, scan_days, with_regime_tags


DEFAULT_OUTPUT = Path("research/outputs/scans")


def _format_pct(v) -> str:
    if pd.isna(v):
        return "-"
    return f"{v*100:+.1f}%"


def _print_shortlist(df: pd.DataFrame, title: str, sort_col: str, ascending: bool, n: int = 10) -> None:
    if df.empty:
        return
    print()
    print(f"== {title} == (sorted by {sort_col})")
    sub = df.sort_values(sort_col, ascending=ascending).head(n)
    cols = [
        "utc_day",
        "regime",
        "rankable_symbols",
        "max_24h_pct_top",
        "top_symbol",
        "count_at_10pct",
        "count_at_20pct",
        "count_at_50pct",
        "count_at_100pct",
        "fraction_up_5pct",
        "btcusdt_max_24h_pct",
        "ethusdt_max_24h_pct",
    ]
    avail = [c for c in cols if c in sub.columns]
    view = sub[avail].copy()
    if "utc_day" in view.columns:
        view["utc_day"] = view["utc_day"].dt.strftime("%Y-%m-%d")
    for pcol in ["max_24h_pct_top", "fraction_up_5pct", "btcusdt_max_24h_pct", "ethusdt_max_24h_pct"]:
        if pcol in view.columns:
            view[pcol] = view[pcol].apply(_format_pct)
    print(view.to_string(index=False))


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--start", required=True, help="UTC start (e.g. 2026-04-01)")
    p.add_argument("--end", required=True, help="UTC end exclusive (e.g. 2026-05-01)")
    p.add_argument("--universe", default="historical_download")
    p.add_argument("--output", type=Path, default=None, help="optional CSV output path")
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")
    cfg = DayCurateConfig(universe_name=args.universe)

    print(f"[scan] range=[{args.start}, {args.end}) universe={args.universe}")
    print(f"[scan] universe size: {len(api.symbols_in_universe(args.universe))}")

    t0 = time.perf_counter()
    summary = scan_days(api, start=args.start, end=args.end, cfg=cfg)
    elapsed = time.perf_counter() - t0
    print(f"[scan] days={len(summary)}  elapsed={elapsed:.1f}s")

    if summary.empty:
        print("[scan] no data in range")
        return 1

    tagged = with_regime_tags(summary)

    # Regime tag summary
    print()
    print("[regime distribution]")
    print(tagged["regime"].value_counts().to_string())

    # Shortlists
    _print_shortlist(tagged, "biggest single mover", "max_24h_pct_top", ascending=False)
    _print_shortlist(tagged, "most rallies at 20%", "count_at_20pct", ascending=False)
    _print_shortlist(tagged, "most rallies at 50%", "count_at_50pct", ascending=False)
    _print_shortlist(tagged, "most rallies at 100%", "count_at_100pct", ascending=False)
    _print_shortlist(tagged, "broadest up day", "fraction_up_5pct", ascending=False)
    _print_shortlist(tagged, "BTC-up days (for context-driven rallies)", "btcusdt_max_24h_pct", ascending=False, n=5)

    # Diverse-regime sample
    print()
    print("[one example per regime]")
    rep = (
        tagged.sort_values(["regime", "count_at_20pct", "max_24h_pct_top"], ascending=[True, False, False])
        .groupby("regime", sort=False)
        .head(1)
    )
    rep_view = rep[["utc_day", "regime", "rankable_symbols", "max_24h_pct_top", "top_symbol", "count_at_20pct", "count_at_50pct"]].copy()
    rep_view["utc_day"] = rep_view["utc_day"].dt.strftime("%Y-%m-%d")
    rep_view["max_24h_pct_top"] = rep_view["max_24h_pct_top"].apply(_format_pct)
    print(rep_view.to_string(index=False))

    # Write full summary
    if args.output is None:
        DEFAULT_OUTPUT.mkdir(parents=True, exist_ok=True)
        out_path = DEFAULT_OUTPUT / f"daily_summary_{args.start}_{args.end}.csv"
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        out_path = args.output
    tagged.to_csv(out_path, index=False)
    print()
    print(f"[scan] wrote full summary to {out_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
