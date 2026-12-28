from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from qabyss.provider.klines import read_klines_many


KLINE_GAINER_COLUMNS = [
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "quote_volume",
    "count",
    "taker_buy_volume",
    "taker_buy_quote_volume",
]

GAINER_FEATURE_COLUMNS = [
    "close_24h_ago",
    "close_now",
    "price_change_24h",
    "price_change_pct_24h",
    "high_24h",
    "low_24h",
    "volume_24h",
    "quote_volume_24h",
    "trade_count_24h",
    "taker_buy_quote_volume_24h",
    "bars_seen_24h",
    "has_full_24h_window",
    "range_pct_24h",
    "taker_buy_ratio_24h",
    "gainer_rank",
]


@dataclass(frozen=True)
class GainerConfig:
    interval: str = "1m"
    lookback_minutes: int = 1440
    min_coverage_ratio: float = 0.98
    top_n: int | None = None


def gainer_history(
    api,
    *,
    start: Any,
    end: Any,
    universe: str = "historical_download",
    symbols: Sequence[str] | None = None,
    config: GainerConfig = GainerConfig(),
) -> pd.DataFrame:
    resolved_symbols = _resolve_symbols(api, universe=universe, symbols=symbols)
    start_ts = _normalize_utc_timestamp(start)
    end_ts = _normalize_utc_timestamp(end)
    if start_ts >= end_ts:
        raise ValueError("start must be earlier than end")
    if not resolved_symbols:
        return _empty_gainer_frame()

    frames: list[pd.DataFrame] = []
    chunk_span = pd.Timedelta(days=1)
    chunk_start = start_ts
    while chunk_start < end_ts:
        chunk_end = min(chunk_start + chunk_span, end_ts)
        frame = _gainer_history_chunk(
            api,
            symbols=resolved_symbols,
            start_ts=chunk_start,
            end_ts=chunk_end,
            config=config,
        )
        if not frame.empty:
            frames.append(frame)
        chunk_start = chunk_end

    if not frames:
        return _empty_gainer_frame()

    combined = pd.concat(frames, ignore_index=True)
    combined.attrs["qabyss"] = {
        "exchange": api.exchange,
        "market": api.market,
        "view": "gainer_history",
        "dataset": "klines",
        "interval": config.interval,
        "lookback_minutes": config.lookback_minutes,
        "min_coverage_ratio": config.min_coverage_ratio,
        "top_n": config.top_n,
        "start": start_ts.isoformat(),
        "end": end_ts.isoformat(),
        "symbols_count": len(resolved_symbols),
        "universe": universe,
    }
    return combined.reset_index(drop=True)


def gainer_snapshot(
    api,
    *,
    timestamp: Any,
    universe: str = "historical_download",
    symbols: Sequence[str] | None = None,
    config: GainerConfig = GainerConfig(),
) -> pd.DataFrame:
    timestamp_ts = _normalize_utc_timestamp(timestamp)
    interval_delta = _interval_to_timedelta(config.interval)
    history = gainer_history(
        api,
        start=timestamp_ts.isoformat(),
        end=(timestamp_ts + interval_delta).isoformat(),
        universe=universe,
        symbols=symbols,
        config=config,
    )
    if history.empty:
        return history

    snapshot = history.loc[history["open_time"] == timestamp_ts].copy()
    snapshot = snapshot.sort_values(["gainer_rank", "symbol"], na_position="last").reset_index(drop=True)
    snapshot.attrs["qabyss"] = {
        **history.attrs.get("qabyss", {}),
        "view": "gainer_snapshot",
        "timestamp": timestamp_ts.isoformat(),
    }
    return snapshot


def add_rolling_24h_gainer_features(
    df: pd.DataFrame,
    *,
    interval: str,
    lookback_minutes: int = 1440,
    min_coverage_ratio: float = 0.98,
) -> pd.DataFrame:
    if df.empty:
        return df

    lookback_bars = _lookback_bars(interval=interval, lookback_minutes=lookback_minutes)
    df = df.sort_values(["symbol", "open_time"]).copy()
    grouped = df.groupby("symbol", group_keys=False, sort=False)

    close_24h_ago = grouped["close"].shift(lookback_bars)
    df["close_24h_ago"] = close_24h_ago
    df["close_now"] = df["close"]

    df["price_change_24h"] = df["close_now"] - df["close_24h_ago"]
    df["price_change_pct_24h"] = (df["close_now"] / df["close_24h_ago"] - 1.0) * 100.0

    df["high_24h"] = grouped["high"].rolling(lookback_bars, min_periods=1).max().reset_index(level=0, drop=True)
    df["low_24h"] = grouped["low"].rolling(lookback_bars, min_periods=1).min().reset_index(level=0, drop=True)
    df["volume_24h"] = grouped["volume"].rolling(lookback_bars, min_periods=1).sum().reset_index(level=0, drop=True)
    df["quote_volume_24h"] = grouped["quote_volume"].rolling(lookback_bars, min_periods=1).sum().reset_index(level=0, drop=True)
    df["trade_count_24h"] = grouped["count"].rolling(lookback_bars, min_periods=1).sum().reset_index(level=0, drop=True)
    df["taker_buy_quote_volume_24h"] = (
        grouped["taker_buy_quote_volume"].rolling(lookback_bars, min_periods=1).sum().reset_index(level=0, drop=True)
    )
    df["bars_seen_24h"] = grouped["close"].rolling(lookback_bars, min_periods=1).count().reset_index(level=0, drop=True)

    min_bars = max(1, math.ceil(lookback_bars * min_coverage_ratio))
    df["has_full_24h_window"] = df["bars_seen_24h"] >= min_bars
    df["range_pct_24h"] = (df["high_24h"] / df["low_24h"].replace(0.0, np.nan) - 1.0) * 100.0
    df["taker_buy_ratio_24h"] = df["taker_buy_quote_volume_24h"] / df["quote_volume_24h"].replace(0.0, np.nan)
    return df


def rank_gainers(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    ranked = df.copy()
    valid = ranked["has_full_24h_window"] & ranked["price_change_pct_24h"].notna()
    ranked["gainer_rank"] = pd.Series(pd.array([pd.NA] * len(ranked), dtype="Int64"), index=ranked.index)
    ranked.loc[valid, "gainer_rank"] = (
        ranked.loc[valid]
        .groupby("open_time")["price_change_pct_24h"]
        .rank(method="first", ascending=False)
        .astype("Int64")
    )
    return ranked.sort_values(["open_time", "gainer_rank", "symbol"], na_position="last").reset_index(drop=True)


def _gainer_history_chunk(
    api,
    *,
    symbols: Sequence[str],
    start_ts: pd.Timestamp,
    end_ts: pd.Timestamp,
    config: GainerConfig,
) -> pd.DataFrame:
    read_start = start_ts - timedelta(minutes=config.lookback_minutes)
    frame = read_klines_many(
        root=api.data_root,
        symbols=symbols,
        interval=config.interval,
        exchange=api.exchange,
        market=api.market,
        start=read_start.isoformat(),
        end=end_ts.isoformat(),
        columns=KLINE_GAINER_COLUMNS,
        timestamp_mode="datetime",
        numeric_mode="float64",
    )
    if frame.empty:
        return _empty_gainer_frame()

    frame = add_rolling_24h_gainer_features(
        frame,
        interval=config.interval,
        lookback_minutes=config.lookback_minutes,
        min_coverage_ratio=config.min_coverage_ratio,
    )
    frame = rank_gainers(frame)
    frame = frame.loc[(frame["open_time"] >= start_ts) & (frame["open_time"] < end_ts)]
    if config.top_n is not None:
        frame = frame.loc[frame["gainer_rank"].le(config.top_n)]
    return frame.reset_index(drop=True)


def _resolve_symbols(api, *, universe: str, symbols: Sequence[str] | None) -> list[str]:
    if symbols is not None:
        return [str(symbol).upper() for symbol in symbols]
    return api.symbols_in_universe(universe)


def _normalize_utc_timestamp(value: Any) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def _interval_to_timedelta(interval: str) -> pd.Timedelta:
    value = int(interval[:-1])
    unit = interval[-1]
    if unit == "m":
        return pd.Timedelta(minutes=value)
    if unit == "h":
        return pd.Timedelta(hours=value)
    if unit == "d":
        return pd.Timedelta(days=value)
    raise ValueError(f"unsupported interval for gainer analytics: {interval}")


def _lookback_bars(*, interval: str, lookback_minutes: int) -> int:
    interval_delta = _interval_to_timedelta(interval)
    interval_minutes = interval_delta.total_seconds() / 60.0
    if interval_minutes <= 0:
        raise ValueError(f"unsupported interval for gainer analytics: {interval}")
    return max(1, math.ceil(lookback_minutes / interval_minutes))


def _empty_gainer_frame() -> pd.DataFrame:
    payload: dict[str, pd.Series] = {}
    for column in KLINE_GAINER_COLUMNS:
        if column == "open_time":
            payload[column] = pd.Series(pd.DatetimeIndex([], tz="UTC"))
        elif column == "count":
            payload[column] = pd.Series(dtype="int32")
        else:
            payload[column] = pd.Series(dtype="float64")
    payload["symbol"] = pd.Series(dtype=object)
    for column in GAINER_FEATURE_COLUMNS:
        if column == "gainer_rank":
            payload[column] = pd.Series(dtype="Int64")
        elif column == "has_full_24h_window":
            payload[column] = pd.Series(dtype="bool")
        elif column == "bars_seen_24h":
            payload[column] = pd.Series(dtype="float64")
        else:
            payload[column] = pd.Series(dtype="float64")
    return pd.DataFrame(payload)
