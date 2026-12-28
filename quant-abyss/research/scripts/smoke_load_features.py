"""Smoke test: load one day for a small universe and compute features.

Run with:
    python -m research.scripts.smoke_load_features
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.features import FeatureConfig, compute_features
from research.phase2.loader import DayLoader


SMOKE_SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT",
    "BNBUSDT",
    "1000PEPEUSDT",
    "DOGEUSDT",
    "AVAXUSDT",
    "LINKUSDT",
    "OPUSDT",
    "ARBUSDT",
]

SMOKE_DATE = "2026-04-15"


def _format_pct(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "0.0%"
    return f"{100.0 * numerator / denominator:.1f}%"


def main() -> int:
    api = AbyssAPI(data_root=Path("data"), market="usdm_futures")

    print(f"[smoke] symbols={len(SMOKE_SYMBOLS)} date={SMOKE_DATE}")
    print(f"[smoke] universe sample: {SMOKE_SYMBOLS}")

    loader = DayLoader(api, interval="5m")

    t0 = time.perf_counter()
    result = loader.load(SMOKE_DATE, symbols=SMOKE_SYMBOLS)
    t_load = time.perf_counter() - t0

    print()
    print(f"[load] bars rows={len(result.bars):,} cols={result.bars.shape[1]} "
          f"elapsed={t_load:.2f}s")
    print(f"[load] window: preroll={result.window.preroll_start.isoformat()} "
          f"day=[{result.window.day_start.isoformat()}, {result.window.day_end.isoformat()}) "
          f"postroll_end={result.window.postroll_end.isoformat()}")
    print(f"[load] expected per-symbol total bars = {result.window.expected_bars_total} "
          f"(preroll={result.window.expected_bars_preroll}, day={result.window.expected_bars_day})")

    print()
    print("[coverage]")
    cov = result.coverage.copy()
    print(cov.to_string(float_format=lambda v: f"{v:.3f}"))

    if result.bars.empty:
        print("[smoke] bars is empty; abort")
        return 1

    # Show the raw kline schema we got back
    print()
    print(f"[raw cols] {list(result.bars.columns)}")
    print(f"[raw dtypes]\n{result.bars.dtypes}")
    print(f"[raw sample]\n{result.bars.head(3).to_string()}")

    # Compute features
    t0 = time.perf_counter()
    features = compute_features(result.bars, cfg=FeatureConfig())
    t_feat = time.perf_counter() - t0
    print()
    print(f"[features] rows={len(features):,} cols={features.shape[1]} elapsed={t_feat:.2f}s")
    new_cols = [c for c in features.columns if c not in result.bars.columns]
    print(f"[features] added {len(new_cols)} new columns")
    for c in new_cols:
        print(f"  + {c}")

    # NaN profile on the DAY (not preroll) — these are the bars we actually study
    day_mask = (
        (features["open_time"] >= result.window.day_start)
        & (features["open_time"] < result.window.day_end)
    )
    day_df = features[day_mask]
    print()
    print(f"[day] rows={len(day_df):,}  symbols_with_day_data="
          f"{day_df['symbol'].nunique()}/{len(SMOKE_SYMBOLS)}")

    print()
    print("[day NaN profile] (% NaN within day window, per feature)")
    nans = day_df[new_cols].isna().mean().sort_values(ascending=False)
    for col, pct in nans.items():
        if pct > 0.0:
            print(f"  {col:32s}  {pct*100:6.2f}% NaN")
    print("  (features not shown are 0% NaN on the day window)")

    # Sanity: ranges of bounded features
    print()
    print("[bounded-feature sanity]")
    for col, lo, hi in [
        ("buy_pressure", 0.0, 1.0),
        ("close_position", 0.0, 1.0),
        ("vwap_position", 0.0, 1.0),
        ("pos_in_range_24h", 0.0, 1.0),
        ("rank_pct", 0.0, 1.0),
    ]:
        if col in day_df.columns:
            s = day_df[col].dropna()
            if not s.empty:
                ok = ((s >= lo - 1e-9) & (s <= hi + 1e-9)).all()
                print(f"  {col:24s}  min={s.min():.4f}  max={s.max():.4f}  in_bounds={ok}")

    # Describe z-score distributions on the day
    print()
    print("[z-score sanity on day]")
    z_cols = [c for c in new_cols if "_z_" in c]
    z_summary = day_df[z_cols].describe().T[["count", "mean", "std", "min", "max"]]
    print(z_summary.to_string(float_format=lambda v: f"{v:.3f}"))

    # Top gainer at the last bar of the day
    last_bar = day_df["open_time"].max()
    snap = day_df[day_df["open_time"] == last_bar].sort_values("price_change_pct_24h", ascending=False)
    print()
    print(f"[last bar = {last_bar}] top 24h gainers in this sample:")
    cols_show = [
        "symbol",
        "close",
        "price_change_pct_24h",
        "gainer_rank",
        "rank_velocity_1h",
        "volume_24h",
        "quote_volume_24h",
        "buy_pressure_24h",
        "pos_in_range_24h",
    ]
    cols_show = [c for c in cols_show if c in snap.columns]
    print(snap[cols_show].to_string(index=False, float_format=lambda v: f"{v:.4f}"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
