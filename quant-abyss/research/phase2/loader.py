"""Day loader.

Reads klines for one observation day D, with preroll [D-3, D) and postroll [D+1, D+2).
Operates on a single interval (default 5m) over a configurable universe.

Returns:
  - bars        : tidy DataFrame keyed on (symbol, open_time) with raw kline columns
  - coverage    : per-symbol bar counts + coverage ratios + "traded_on_day" flag
  - window      : the time window object (preroll/day/postroll boundaries)

The loader is intentionally thin. Feature derivation lives in features.py.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI


INTERVAL_SECONDS: dict[str, int] = {
    "1m": 60,
    "3m": 180,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "2h": 7200,
    "4h": 14400,
    "6h": 21600,
    "8h": 28800,
    "12h": 43200,
    "1d": 86400,
}


@dataclass(frozen=True)
class LoadWindow:
    day_start: datetime
    day_end: datetime
    preroll_start: datetime
    postroll_end: datetime
    interval: str

    @property
    def interval_seconds(self) -> int:
        return INTERVAL_SECONDS[self.interval]

    @property
    def expected_bars_total(self) -> int:
        span = int((self.postroll_end - self.preroll_start).total_seconds())
        return span // self.interval_seconds

    @property
    def expected_bars_day(self) -> int:
        return 86400 // self.interval_seconds

    @property
    def expected_bars_preroll(self) -> int:
        span = int((self.day_start - self.preroll_start).total_seconds())
        return span // self.interval_seconds


def _parse_day_utc(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def build_window(
    date: str | datetime,
    *,
    interval: str = "5m",
    preroll_hours: int = 72,
    postroll_hours: int = 24,
) -> LoadWindow:
    if interval not in INTERVAL_SECONDS:
        raise ValueError(f"unsupported interval: {interval}")
    day_start = _parse_day_utc(date)
    return LoadWindow(
        day_start=day_start,
        day_end=day_start + timedelta(days=1),
        preroll_start=day_start - timedelta(hours=preroll_hours),
        postroll_end=day_start + timedelta(days=1, hours=postroll_hours),
        interval=interval,
    )


@dataclass
class LoadResult:
    window: LoadWindow
    bars: pd.DataFrame
    coverage: pd.DataFrame
    universe_requested: list[str]

    @property
    def universe_traded(self) -> list[str]:
        return self.coverage.index[self.coverage["traded_on_day"]].tolist()

    @property
    def universe_with_full_preroll(self) -> list[str]:
        mask = self.coverage["traded_on_day"] & self.coverage["has_full_preroll"]
        return self.coverage.index[mask].tolist()


class DayLoader:
    def __init__(
        self,
        api: AbyssAPI,
        *,
        interval: str = "5m",
        universe_name: str = "historical_download",
    ) -> None:
        self.api = api
        self.interval = interval
        self.universe_name = universe_name

    def load(
        self,
        date: str | datetime,
        *,
        symbols: Iterable[str] | None = None,
        preroll_hours: int = 72,
        postroll_hours: int = 24,
    ) -> LoadResult:
        window = build_window(
            date,
            interval=self.interval,
            preroll_hours=preroll_hours,
            postroll_hours=postroll_hours,
        )
        universe = (
            [s.upper() for s in symbols]
            if symbols is not None
            else self.api.symbols_in_universe(self.universe_name)
        )
        bars = self.api.read_klines_many(
            symbols=universe,
            interval=self.interval,
            start=window.preroll_start,
            end=window.postroll_end,
            timestamp_mode="datetime",
            numeric_mode="float64",
        )
        coverage = self._coverage_report(bars, universe, window)
        return LoadResult(
            window=window,
            bars=bars,
            coverage=coverage,
            universe_requested=universe,
        )

    @staticmethod
    def _coverage_report(
        bars: pd.DataFrame,
        universe: list[str],
        window: LoadWindow,
    ) -> pd.DataFrame:
        expected_total = max(window.expected_bars_total, 1)
        expected_day = max(window.expected_bars_day, 1)
        expected_preroll = max(window.expected_bars_preroll, 1)

        if bars.empty:
            empty_idx = pd.Index(universe, name="symbol")
            return pd.DataFrame(
                {
                    "bars_total": 0,
                    "bars_day": 0,
                    "bars_preroll": 0,
                    "coverage_total": 0.0,
                    "coverage_day": 0.0,
                    "coverage_preroll": 0.0,
                    "first_bar": pd.NaT,
                    "last_bar": pd.NaT,
                    "traded_on_day": False,
                    "has_full_preroll": False,
                },
                index=empty_idx,
            )

        total = bars.groupby("symbol")["open_time"].count().rename("bars_total")
        first = bars.groupby("symbol")["open_time"].min().rename("first_bar")
        last = bars.groupby("symbol")["open_time"].max().rename("last_bar")

        in_day = bars[
            (bars["open_time"] >= window.day_start) & (bars["open_time"] < window.day_end)
        ]
        in_preroll = bars[
            (bars["open_time"] >= window.preroll_start) & (bars["open_time"] < window.day_start)
        ]
        day_counts = in_day.groupby("symbol")["open_time"].count().rename("bars_day")
        preroll_counts = in_preroll.groupby("symbol")["open_time"].count().rename("bars_preroll")

        cov = pd.concat([total, day_counts, preroll_counts, first, last], axis=1)
        cov = cov.reindex(universe).fillna({"bars_total": 0, "bars_day": 0, "bars_preroll": 0})
        cov["bars_total"] = cov["bars_total"].astype(int)
        cov["bars_day"] = cov["bars_day"].astype(int)
        cov["bars_preroll"] = cov["bars_preroll"].astype(int)
        cov["coverage_total"] = cov["bars_total"] / expected_total
        cov["coverage_day"] = cov["bars_day"] / expected_day
        cov["coverage_preroll"] = cov["bars_preroll"] / expected_preroll
        cov["traded_on_day"] = cov["bars_day"] > 0
        cov["has_full_preroll"] = cov["coverage_preroll"] >= 0.97  # allow ~3% gaps
        cov.index.name = "symbol"
        return cov.sort_values(
            ["traded_on_day", "coverage_day", "coverage_preroll"],
            ascending=[False, False, False],
        )
