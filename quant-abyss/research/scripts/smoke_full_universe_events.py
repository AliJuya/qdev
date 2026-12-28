"""Full-universe smoke: load + featurize + detect events on the entire historical_download universe.

Run with:
    python -m research.scripts.smoke_full_universe_events
    python -m research.scripts.smoke_full_universe_events --date 2026-04-15
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.events import (
    EventDetectorConfig,
    detect_events,
    enrich_events,
    events_to_frame,
)
from research.phase2.features import FeatureConfig, compute_features
from research.phase2.loader import DayLoader


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--date", default="2026-04-15")
    p.add_argument("--rally-pct", type=float, default=0.20)
    p.add_argument("--universe", default="historical_download")
    args = p.parse_args()

    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")
    loader = DayLoader(api, interval="5m", universe_name=args.universe)

    print(f"[full-smoke] date={args.date} universe={args.universe} rally_threshold={args.rally_pct:.0%}")
    print(f"[full-smoke] requested universe size: {len(api.symbols_in_universe(args.universe))}")

    t0 = time.perf_counter()
    result = loader.load(args.date)
    t_load = time.perf_counter() - t0
    print(f"[load] rows={len(result.bars):,}  elapsed={t_load:.1f}s")
    print(
        f"[load] traded_on_day={result.coverage['traded_on_day'].sum()}/"
        f"{len(result.coverage)}  "
        f"with_full_preroll={result.coverage['has_full_preroll'].sum()}"
    )

    if result.bars.empty:
        print("[full-smoke] bars empty; abort")
        return 1

    # Restrict feature/event work to symbols that traded on D (others are noise here)
    traded = set(result.universe_traded)
    bars = result.bars[result.bars["symbol"].isin(traded)].copy()
    print(f"[load] bars after restricting to traded_on_day: {len(bars):,} rows, "
          f"{bars['symbol'].nunique()} symbols")

    t0 = time.perf_counter()
    features = compute_features(bars, cfg=FeatureConfig())
    t_feat = time.perf_counter() - t0
    print(f"[features] rows={len(features):,} cols={features.shape[1]} elapsed={t_feat:.1f}s")

    t0 = time.perf_counter()
    cfg = EventDetectorConfig(rally_threshold=args.rally_pct)
    events = detect_events(
        features,
        day_start=result.window.day_start,
        day_end=result.window.day_end,
        cfg=cfg,
    )
    t_evt = time.perf_counter() - t0
    print(f"[events] detected={len(events)} elapsed={t_evt:.2f}s")

    if not events:
        print("[full-smoke] no events; try a different day or lower threshold")
        return 0

    df = events_to_frame(events)
    enriched = enrich_events(df, features)

    # Headline distributions
    print()
    print("[events by cleanliness]")
    print(enriched["label_cleanliness"].value_counts().to_string())
    print()
    print("[events by shape]")
    print(enriched["label_shape"].value_counts().to_string())
    print()
    print("[events by novelty]")
    print(enriched["label_novelty"].value_counts().to_string())

    # Joint matrix
    print()
    print("[cleanliness x shape]")
    print(pd.crosstab(enriched["label_cleanliness"], enriched["label_shape"]).to_string())

    # Liquidity decile distribution
    print()
    print("[events by liquidity decile at anchor]  (1 = most liquid, 10 = least)")
    decile_counts = enriched["liquidity_decile_at_anchor"].value_counts().sort_index()
    print(decile_counts.to_string())

    # Time-of-day histogram (UTC hour of anchor)
    print()
    print("[events by anchor hour UTC]")
    hour_counts = enriched["anchor_time"].dt.hour.value_counts().sort_index()
    print(hour_counts.to_string())

    # Top 20 by peak return
    print()
    print("[top 20 by peak_return]")
    cols_show = [
        "symbol",
        "anchor_time",
        "peak_time",
        "peak_return_pct",
        "time_to_peak_min",
        "max_1h_burst_pct",
        "retrace_6h_pct",
        "retrace_24h_pct",
        "label_cleanliness",
        "label_shape",
        "label_novelty",
        "liquidity_decile_at_anchor",
        "gainer_rank_at_anchor",
        "gainer_rank_at_peak",
        "rank_velocity_1h_at_anchor",
        "quote_volume_24h_at_anchor",
    ]
    show = enriched[cols_show].head(20).copy()
    show["peak_return_pct"] = (show["peak_return_pct"] * 100).round(1)
    show["max_1h_burst_pct"] = (show["max_1h_burst_pct"] * 100).round(1)
    show["retrace_6h_pct"] = (show["retrace_6h_pct"] * 100).round(0)
    show["retrace_24h_pct"] = (show["retrace_24h_pct"] * 100).round(0)
    show["quote_volume_24h_at_anchor"] = show["quote_volume_24h_at_anchor"].apply(
        lambda v: f"{v/1e6:.1f}M" if pd.notna(v) else "-"
    )
    print(show.to_string(index=False))

    # Aggregate stats per stratum
    print()
    print("[median peak_return by cleanliness x shape] (%)")
    pivot = enriched.pivot_table(
        index="label_cleanliness",
        columns="label_shape",
        values="peak_return_pct",
        aggfunc="median",
    )
    print((pivot * 100).round(1).to_string())

    print()
    print("[median time_to_peak_min by cleanliness x shape]")
    pivot2 = enriched.pivot_table(
        index="label_cleanliness",
        columns="label_shape",
        values="time_to_peak_min",
        aggfunc="median",
    )
    print(pivot2.round(0).to_string())

    print()
    print("[liquidity decile -> median peak_return %]  (where most rallies live)")
    by_dec = enriched.groupby("liquidity_decile_at_anchor")["peak_return_pct"].agg(["count", "median", "max"])
    by_dec["median"] = (by_dec["median"] * 100).round(1)
    by_dec["max"] = (by_dec["max"] * 100).round(1)
    print(by_dec.to_string())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
