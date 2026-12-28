"""Event detection and labeling.

An event = one rally on one symbol whose peak occurs on day D.

Detection algorithm per symbol:
  1. In the search window [D, D+1d), find the bar holding the highest `high` — the peak.
  2. Walk back up to `anchor_lookback_bars` bars; the anchor is the bar with the lowest `low`.
  3. Event qualifies iff peak_return = peak_high / anchor_low - 1 >= rally_threshold.

Labels (orthogonal axes):
  - cleanliness  : clean | moderate | pump_dump
        clean       :  retrace_24h <= 0.30
        pump_dump   :  retrace_6h  >= 0.70
        moderate    :  otherwise
    where retrace_X = (peak_high - min(low) in next X) / (peak_high - anchor_low)
  - shape        : spike | diffuse
        spike       :  at least one rolling 1h window during the rally with >= 5% gain
        diffuse     :  otherwise
  - novelty      : new_listing | mature
        new_listing :  symbol has < 72h of bars before anchor
        mature      :  otherwise

Per-event metrics include time-to-peak, max-1h burst, peak return,
6h/24h retrace ratios, and 24h forward path stats.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class EventDetectorConfig:
    interval: str = "5m"
    bars_per_24h: int = 288
    bars_per_6h: int = 72
    bars_per_1h: int = 12
    rally_threshold: float = 0.20            # peak return >= 20%
    anchor_lookback_bars: int = 288          # foot can be up to 24h before peak
    clean_max_retrace_24h: float = 0.30
    pump_dump_min_retrace_6h: float = 0.70
    spike_min_1h_burst: float = 0.05
    new_listing_max_preroll_bars: int = 864  # < 72h history at anchor → new listing


@dataclass
class Event:
    symbol: str
    anchor_time: pd.Timestamp
    peak_time: pd.Timestamp
    anchor_low: float
    peak_high: float
    peak_close: float
    peak_return_pct: float
    time_to_peak_min: int
    max_1h_burst_pct: float
    retrace_6h_pct: float
    retrace_24h_pct: float
    fwd_24h_min_low: float
    fwd_24h_max_high: float
    label_cleanliness: str
    label_shape: str
    label_novelty: str
    bars_in_history_before_anchor: int
    # Cross-references for downstream feature extraction
    anchor_idx: int = field(repr=False)
    peak_idx: int = field(repr=False)

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "anchor_time": self.anchor_time,
            "peak_time": self.peak_time,
            "anchor_low": self.anchor_low,
            "peak_high": self.peak_high,
            "peak_close": self.peak_close,
            "peak_return_pct": self.peak_return_pct,
            "time_to_peak_min": self.time_to_peak_min,
            "max_1h_burst_pct": self.max_1h_burst_pct,
            "retrace_6h_pct": self.retrace_6h_pct,
            "retrace_24h_pct": self.retrace_24h_pct,
            "fwd_24h_min_low": self.fwd_24h_min_low,
            "fwd_24h_max_high": self.fwd_24h_max_high,
            "label_cleanliness": self.label_cleanliness,
            "label_shape": self.label_shape,
            "label_novelty": self.label_novelty,
            "bars_in_history_before_anchor": self.bars_in_history_before_anchor,
        }


def detect_events_for_symbol(
    bars: pd.DataFrame,
    *,
    day_start: datetime,
    day_end: datetime,
    cfg: EventDetectorConfig = EventDetectorConfig(),
) -> list[Event]:
    """Find at most one event per (symbol, day): the rally that peaks on day D."""
    if bars.empty:
        return []
    df = bars.sort_values("open_time", kind="stable").reset_index(drop=True)
    symbol = df["symbol"].iloc[0]

    in_day = (df["open_time"] >= day_start) & (df["open_time"] < day_end)
    day_slice = df[in_day]
    if day_slice.empty:
        return []

    peak_idx = int(day_slice["high"].idxmax())
    peak_high = float(df.at[peak_idx, "high"])
    peak_close = float(df.at[peak_idx, "close"])
    peak_time = df.at[peak_idx, "open_time"]

    anchor_start = max(0, peak_idx - cfg.anchor_lookback_bars)
    pre_peak = df.iloc[anchor_start : peak_idx + 1]
    anchor_idx = int(pre_peak["low"].idxmin())
    anchor_low = float(df.at[anchor_idx, "low"])
    anchor_time = df.at[anchor_idx, "open_time"]

    if anchor_low <= 0 or anchor_idx >= peak_idx:
        return []

    peak_return = peak_high / anchor_low - 1.0
    if peak_return < cfg.rally_threshold:
        return []

    time_to_peak_min = int((peak_time - anchor_time).total_seconds() // 60)

    # Max 1h burst during the rally
    rally_close = df["close"].iloc[anchor_idx : peak_idx + 1].to_numpy()
    if len(rally_close) > cfg.bars_per_1h:
        prior = rally_close[: -cfg.bars_per_1h]
        later = rally_close[cfg.bars_per_1h :]
        max_1h_burst = float(np.max(later / prior - 1.0))
    else:
        max_1h_burst = float(rally_close[-1] / rally_close[0] - 1.0)

    # Forward 6h and 24h drawdowns from peak
    rally_height = peak_high - anchor_low
    fwd_6h_end = min(len(df), peak_idx + cfg.bars_per_6h + 1)
    fwd_24h_end = min(len(df), peak_idx + cfg.bars_per_24h + 1)
    post_6h = df.iloc[peak_idx:fwd_6h_end]
    post_24h = df.iloc[peak_idx:fwd_24h_end]
    if not post_6h.empty and rally_height > 0:
        retrace_6h = float((peak_high - post_6h["low"].min()) / rally_height)
    else:
        retrace_6h = 0.0
    if not post_24h.empty and rally_height > 0:
        retrace_24h = float((peak_high - post_24h["low"].min()) / rally_height)
        fwd_24h_min_low = float(post_24h["low"].min())
        fwd_24h_max_high = float(post_24h["high"].max())
    else:
        retrace_24h = 0.0
        fwd_24h_min_low = peak_high
        fwd_24h_max_high = peak_high

    # Labels
    if retrace_6h >= cfg.pump_dump_min_retrace_6h:
        cleanliness = "pump_dump"
    elif retrace_24h <= cfg.clean_max_retrace_24h:
        cleanliness = "clean"
    else:
        cleanliness = "moderate"
    shape = "spike" if max_1h_burst >= cfg.spike_min_1h_burst else "diffuse"
    novelty = (
        "new_listing"
        if anchor_idx < cfg.new_listing_max_preroll_bars
        else "mature"
    )

    return [
        Event(
            symbol=symbol,
            anchor_time=anchor_time,
            peak_time=peak_time,
            anchor_low=anchor_low,
            peak_high=peak_high,
            peak_close=peak_close,
            peak_return_pct=peak_return,
            time_to_peak_min=time_to_peak_min,
            max_1h_burst_pct=max_1h_burst,
            retrace_6h_pct=retrace_6h,
            retrace_24h_pct=retrace_24h,
            fwd_24h_min_low=fwd_24h_min_low,
            fwd_24h_max_high=fwd_24h_max_high,
            label_cleanliness=cleanliness,
            label_shape=shape,
            label_novelty=novelty,
            bars_in_history_before_anchor=anchor_idx,
            anchor_idx=anchor_idx,
            peak_idx=peak_idx,
        )
    ]


def detect_events(
    bars: pd.DataFrame,
    *,
    day_start: datetime,
    day_end: datetime,
    cfg: EventDetectorConfig = EventDetectorConfig(),
    symbols: Iterable[str] | None = None,
) -> list[Event]:
    """Run per-symbol event detection across a tidy multi-symbol frame."""
    events: list[Event] = []
    if bars.empty:
        return events
    if symbols is not None:
        wanted = set(s.upper() for s in symbols)
        bars = bars[bars["symbol"].isin(wanted)]
    for symbol, group in bars.groupby("symbol", sort=False):
        events.extend(
            detect_events_for_symbol(
                group, day_start=day_start, day_end=day_end, cfg=cfg
            )
        )
    return events


def events_to_frame(events: list[Event]) -> pd.DataFrame:
    if not events:
        return pd.DataFrame(
            columns=[
                "symbol",
                "anchor_time",
                "peak_time",
                "anchor_low",
                "peak_high",
                "peak_close",
                "peak_return_pct",
                "time_to_peak_min",
                "max_1h_burst_pct",
                "retrace_6h_pct",
                "retrace_24h_pct",
                "fwd_24h_min_low",
                "fwd_24h_max_high",
                "label_cleanliness",
                "label_shape",
                "label_novelty",
                "bars_in_history_before_anchor",
            ]
        )
    return pd.DataFrame([e.to_dict() for e in events]).sort_values(
        "peak_return_pct", ascending=False
    ).reset_index(drop=True)


def enrich_events(
    events_df: pd.DataFrame,
    features: pd.DataFrame,
    *,
    liquidity_deciles: int = 10,
) -> pd.DataFrame:
    """Add cross-sectional context columns at the anchor and peak timestamps.

    Columns added:
      - quote_volume_24h_at_anchor / _at_peak
      - liquidity_decile_at_anchor      (1 = most liquid, 10 = least)
      - liquidity_decile_universe_size
      - gainer_rank_at_anchor / _at_peak
      - rank_velocity_1h_at_anchor      (positive = was climbing)
      - price_change_pct_24h_at_anchor / _at_peak
      - buy_pressure_24h_at_anchor / _at_peak
    """
    if events_df.empty:
        return events_df.copy()

    # Build (symbol, open_time) → feature row lookup. Use sets we need.
    needed_cols = [
        "symbol",
        "open_time",
        "quote_volume_24h",
        "gainer_rank",
        "rank_velocity_1h",
        "price_change_pct_24h",
        "buy_pressure_24h",
    ]
    feat = features[needed_cols].copy()
    feat = feat.set_index(["symbol", "open_time"])

    out = events_df.copy()

    def _lookup(symbol: str, ts: pd.Timestamp, col: str):
        try:
            return feat.at[(symbol, ts), col]
        except KeyError:
            return np.nan

    for suffix, ts_col in [("anchor", "anchor_time"), ("peak", "peak_time")]:
        out[f"quote_volume_24h_at_{suffix}"] = [
            _lookup(s, t, "quote_volume_24h") for s, t in zip(out["symbol"], out[ts_col])
        ]
        out[f"gainer_rank_at_{suffix}"] = [
            _lookup(s, t, "gainer_rank") for s, t in zip(out["symbol"], out[ts_col])
        ]
        out[f"price_change_pct_24h_at_{suffix}"] = [
            _lookup(s, t, "price_change_pct_24h") for s, t in zip(out["symbol"], out[ts_col])
        ]
        out[f"buy_pressure_24h_at_{suffix}"] = [
            _lookup(s, t, "buy_pressure_24h") for s, t in zip(out["symbol"], out[ts_col])
        ]

    out["rank_velocity_1h_at_anchor"] = [
        _lookup(s, t, "rank_velocity_1h") for s, t in zip(out["symbol"], out["anchor_time"])
    ]

    # Liquidity decile: rank all symbols at each anchor timestamp by their 24h quote volume.
    # Anchor times vary across events, so compute per-timestamp universe rank then map back.
    anchor_times = out["anchor_time"].unique()
    universe_sizes: dict[pd.Timestamp, int] = {}
    decile_lookups: dict[tuple[pd.Timestamp, str], int] = {}
    feat_by_time = features.groupby("open_time", sort=False)
    for ts in anchor_times:
        try:
            grp = feat_by_time.get_group(ts)
        except KeyError:
            continue
        valid = grp[grp["quote_volume_24h"].notna() & (grp["quote_volume_24h"] > 0)]
        if valid.empty:
            continue
        ranks = valid["quote_volume_24h"].rank(method="min", ascending=False)
        n = len(valid)
        universe_sizes[ts] = n
        deciles = np.ceil(ranks / n * liquidity_deciles).clip(1, liquidity_deciles).astype(int)
        for sym, d in zip(valid["symbol"], deciles):
            decile_lookups[(ts, sym)] = int(d)

    out["liquidity_decile_at_anchor"] = [
        decile_lookups.get((t, s), np.nan) for s, t in zip(out["symbol"], out["anchor_time"])
    ]
    out["liquidity_universe_size_at_anchor"] = [
        universe_sizes.get(t, np.nan) for t in out["anchor_time"]
    ]

    return out
