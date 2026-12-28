"""Full-universe scanner.

Walks the historical universe across a date range, applies a filter chain on
every (symbol, bar), and writes ONE ROW PER FIRE with the features at fire
time and the forward 24h max/min returns. This gives us precision: of all the
bars where the filter fires, what fraction were followed by a rally?

Streams week-by-week to keep memory manageable. Each week chunk gets 3d preroll
for valid z-scores and 1d postroll to compute forward-24h stats.

Output: research/outputs/scans/fires_<start>_<end>_<filter>.parquet
"""
from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.features import FeatureConfig, compute_features
from research.phase2.loader import DayLoader


BARS_PER_24H_5M = 288  # 24h on 5m
SECONDS_PER_5M = 300


@dataclass
class FilterSpec:
    """A single boolean filter condition on a features frame."""
    name: str
    column: str
    op: str            # "ge", "le", "gt", "lt", "between"
    threshold: float | tuple[float, float]

    def apply(self, df: pd.DataFrame) -> pd.Series:
        if self.column not in df.columns:
            raise KeyError(f"filter column not in df: {self.column}")
        s = df[self.column]
        if self.op == "ge":
            return (s >= self.threshold).fillna(False)
        if self.op == "le":
            return (s <= self.threshold).fillna(False)
        if self.op == "gt":
            return (s > self.threshold).fillna(False)
        if self.op == "lt":
            return (s < self.threshold).fillna(False)
        if self.op == "between":
            lo, hi = self.threshold
            return ((s >= lo) & (s <= hi)).fillna(False)
        raise ValueError(f"unknown op: {self.op}")


def apply_filter_chain(df: pd.DataFrame, filters: list[FilterSpec]) -> pd.Series:
    """AND-combine all filters. Returns a boolean Series."""
    if not filters:
        return pd.Series(True, index=df.index)
    out = filters[0].apply(df)
    for f in filters[1:]:
        out = out & f.apply(df)
    return out


def enforce_same_leg_gap(
    fires_in: pd.Series,
    symbols: pd.Series,
    *,
    gap_bars: int,
) -> pd.Series:
    """Per symbol, after a fire, suppress any further fires within `gap_bars` bars.

    This collapses contiguous fires from the same rally leg down to a single
    representative fire (the first one).
    """
    out = np.zeros(len(fires_in), dtype=bool)
    sym = symbols.to_numpy()
    fires_arr = fires_in.to_numpy()
    last_fire_idx_by_sym: dict[object, int] = {}
    prev_sym = None
    for i in range(len(fires_arr)):
        if sym[i] != prev_sym:
            # new symbol; reset
            prev_sym = sym[i]
        if not fires_arr[i]:
            continue
        last_idx = last_fire_idx_by_sym.get(sym[i])
        if last_idx is not None and (i - last_idx) < gap_bars:
            continue
        out[i] = True
        last_fire_idx_by_sym[sym[i]] = i
    return pd.Series(out, index=fires_in.index)


def compute_forward_stats(
    features: pd.DataFrame,
    *,
    forward_bars: int = BARS_PER_24H_5M,
) -> pd.DataFrame:
    """For each row, add forward 24h max-high return and min-low return from the close.

    fwd_max_pct = max(high[t+1 : t+forward_bars+1]) / close[t] - 1
    fwd_min_pct = min(low[t+1 : t+forward_bars+1])  / close[t] - 1   (negative = drawdown)
    Also adds bars-to-max so we can see how fast the rally happened.

    Vectorized per symbol using sliding_window_view.
    """
    from numpy.lib.stride_tricks import sliding_window_view

    df = features.sort_values(["symbol", "open_time"], kind="stable").reset_index(drop=True).copy()

    fwd_max = np.full(len(df), np.nan, dtype=float)
    fwd_min = np.full(len(df), np.nan, dtype=float)
    fwd_max_bars = np.full(len(df), np.nan, dtype=float)

    for sym, grp in df.groupby("symbol", sort=False):
        idx = grp.index.to_numpy()
        high = grp["high"].to_numpy(dtype=float)
        low = grp["low"].to_numpy(dtype=float)
        close = grp["close"].to_numpy(dtype=float)
        n = len(high)
        if n < 2:
            continue

        # Build padded arrays so we can use a fixed-size sliding window of size `forward_bars`.
        # For position i, we want max/min over [i+1, i+1+forward_bars). Padding makes the
        # tail positions return -inf/+inf which we then convert to NaN.
        high_padded = np.concatenate([high[1:], np.full(forward_bars, -np.inf, dtype=float)])
        low_padded = np.concatenate([low[1:], np.full(forward_bars, np.inf, dtype=float)])

        windows_high = sliding_window_view(high_padded, forward_bars)[:n]   # shape (n, forward_bars)
        windows_low = sliding_window_view(low_padded, forward_bars)[:n]

        max_vals = windows_high.max(axis=1)
        min_vals = windows_low.min(axis=1)
        argmax_vals = windows_high.argmax(axis=1) + 1  # +1 because window starts at i+1

        # Convert sentinel to NaN
        max_vals = np.where(np.isfinite(max_vals), max_vals, np.nan)
        min_vals = np.where(np.isfinite(min_vals), min_vals, np.nan)
        # Suppress argmax for tail positions with incomplete forward windows
        tail_mask = np.arange(n) >= n - 1  # last position has zero true forward bars
        # We also want to NaN out positions where the entire forward window is padding (close to end)
        # A row at position i has its window cover [i+1, i+1+forward_bars). The true (non-pad) elements
        # are min(forward_bars, n - 1 - i). If that's 0, the whole window is padding.
        true_forward_bars = np.maximum(0, np.minimum(forward_bars, n - 1 - np.arange(n)))
        no_forward = true_forward_bars <= 0
        max_vals = np.where(no_forward, np.nan, max_vals)
        min_vals = np.where(no_forward, np.nan, min_vals)
        argmax_vals = np.where(no_forward, np.nan, argmax_vals)

        # Pct returns from close[i]
        safe_close = np.where(close > 0, close, np.nan)
        fwd_max[idx] = max_vals / safe_close - 1.0
        fwd_min[idx] = min_vals / safe_close - 1.0
        fwd_max_bars[idx] = argmax_vals

    df["fwd_max_pct"] = fwd_max
    df["fwd_min_pct"] = fwd_min
    df["fwd_max_bars"] = fwd_max_bars
    return df


def scan_week(
    api: AbyssAPI,
    *,
    week_start: datetime,
    week_end: datetime,
    filters: list[FilterSpec],
    same_leg_gap_bars: int,
    feat_cols_for_fires: list[str],
    forward_bars: int = BARS_PER_24H_5M,
) -> pd.DataFrame:
    """Process one week. Returns a DataFrame of fires with features and forward stats."""
    loader = DayLoader(api, interval="5m", universe_name="historical_download")
    # Load with 3d preroll (for z-score warmup) and 1d postroll (for forward stats)
    # Loader uses day_start/day_end as the "day" window; we pass the FULL week as that window
    # by manually constructing a range. Simplest: load multiple days at once.
    preroll_start = week_start - timedelta(days=3)
    postroll_end = week_end + timedelta(days=1)

    universe = api.symbols_in_universe("historical_download")
    bars = api.read_klines_many(
        symbols=universe,
        interval="5m",
        start=preroll_start,
        end=postroll_end,
        timestamp_mode="datetime",
        numeric_mode="float64",
    )
    if bars.empty:
        return pd.DataFrame()

    # Restrict to symbols that have any data in the week
    in_week = bars[(bars["open_time"] >= week_start) & (bars["open_time"] < week_end)]
    active_symbols = set(in_week["symbol"].unique())
    bars = bars[bars["symbol"].isin(active_symbols)].copy()
    if bars.empty:
        return pd.DataFrame()

    features = compute_features(bars, cfg=FeatureConfig(interval="5m"))
    features = compute_forward_stats(features, forward_bars=forward_bars)

    # Only consider bars INSIDE the requested week as candidate fires
    in_week_mask = (features["open_time"] >= week_start) & (features["open_time"] < week_end)
    candidate = features[in_week_mask].reset_index(drop=True)

    # Apply filter chain
    fires_raw = apply_filter_chain(candidate, filters)
    fires_dedup = enforce_same_leg_gap(fires_raw, candidate["symbol"], gap_bars=same_leg_gap_bars)
    fired = candidate[fires_dedup].copy()

    keep_cols = [
        "symbol", "open_time", "close", "high", "low",
        "fwd_max_pct", "fwd_min_pct", "fwd_max_bars",
        *feat_cols_for_fires,
    ]
    keep_cols = [c for c in keep_cols if c in fired.columns]
    return fired[keep_cols].copy()


def scan_range(
    api: AbyssAPI,
    *,
    start: str | datetime,
    end: str | datetime,
    filters: list[FilterSpec],
    same_leg_gap_bars: int = 24,        # 2h on 5m
    feat_cols_for_fires: list[str] | None = None,
    forward_bars: int = BARS_PER_24H_5M,
    week_step_days: int = 7,
) -> pd.DataFrame:
    """Scan a date range in week-sized chunks."""
    start_dt = _parse_utc(start)
    end_dt = _parse_utc(end)
    if end_dt <= start_dt:
        raise ValueError("end must be > start")
    if feat_cols_for_fires is None:
        feat_cols_for_fires = []

    chunks: list[pd.DataFrame] = []
    cursor = start_dt
    while cursor < end_dt:
        next_cursor = min(end_dt, cursor + timedelta(days=week_step_days))
        t0 = time.perf_counter()
        chunk = scan_week(
            api,
            week_start=cursor,
            week_end=next_cursor,
            filters=filters,
            same_leg_gap_bars=same_leg_gap_bars,
            feat_cols_for_fires=feat_cols_for_fires,
            forward_bars=forward_bars,
        )
        elapsed = time.perf_counter() - t0
        print(f"  [{cursor.date()} -> {next_cursor.date()}] fires={len(chunk):,}  elapsed={elapsed:.1f}s", flush=True)
        if not chunk.empty:
            chunks.append(chunk)
        cursor = next_cursor

    if not chunks:
        return pd.DataFrame()
    return pd.concat(chunks, axis=0, ignore_index=True)


def _parse_utc(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


# ---------------------------------------------------------------------------
# Filter library — building blocks for iterative chains
# ---------------------------------------------------------------------------

def baseline_regression_filters(*, min_r2: float = 0.45, min_slope_atr: float = 0.0) -> list[FilterSpec]:
    """User's proposed baseline: positive regression slope AND r2 above threshold."""
    return [
        FilterSpec(name="r2_min", column="reg_r2_12b", op="ge", threshold=min_r2),
        FilterSpec(name="slope_positive", column="reg_slope_atr_12b", op="gt", threshold=min_slope_atr),
    ]
