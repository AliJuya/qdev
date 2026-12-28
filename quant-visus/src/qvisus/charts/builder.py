from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Iterable, Sequence

import pandas as pd

from qvisus.adapters.files import FileMarketAdapter
from qvisus.contracts.market import MarketFrame
from qvisus.contracts.overlays import Marker, OverlaySpec
from qvisus.contracts.panels import PanelSpec, SeriesPoint, SeriesSpec

from .types import ChartObjectType, IndicatorSpec, IndicatorType, MarkType


TIMEFRAME_RULES = {
    "1m": "1min",
    "3m": "3min",
    "5m": "5min",
    "15m": "15min",
    "30m": "30min",
    "1h": "1h",
    "2h": "2h",
    "4h": "4h",
    "6h": "6h",
    "8h": "8h",
    "12h": "12h",
    "1d": "1D",
}


class MarketChartBuilder:
    """Dynamic reusable market-chart scene builder for QuantVisus."""

    def __init__(
        self,
        *,
        frame: pd.DataFrame,
        symbol: str,
        base_timeframe: str,
        timeframe: str,
        start: str | pd.Timestamp | None = None,
        end: str | pd.Timestamp | None = None,
        indicator_specs: Iterable[IndicatorSpec] | None = None,
    ) -> None:
        self.symbol = symbol.upper()
        self.base_timeframe = base_timeframe
        self.timeframe = timeframe
        self.price_series: list[SeriesSpec] = []
        self.panels: list[PanelSpec] = []
        self.overlays: list[OverlaySpec] = []
        self.chart_objects: list[dict[str, object]] = []
        self.indicator_specs: list[IndicatorSpec] = []

        source = self._normalize_base_frame(frame, pair=self.symbol, base_timeframe=base_timeframe)
        if start is not None:
            source = source[source["open_time"] >= self._to_utc_timestamp(start)]
        if end is not None:
            source = source[source["open_time"] <= self._to_utc_timestamp(end)]
        if source.empty:
            raise ValueError("Input market frame is empty after applying range filters.")

        self.start = source["open_time"].iloc[0]
        self.end = source["open_time"].iloc[-1]
        self.df_base = source.reset_index(drop=True)
        self.df = self._resample_klines(self.df_base, self.timeframe)
        self._ensure_plot_ann_column()

        if indicator_specs:
            for spec in indicator_specs:
                self.add_indicator(spec)

    @classmethod
    def from_market_frame(
        cls,
        market: MarketFrame,
        *,
        timeframe: str | None = None,
        start: str | pd.Timestamp | None = None,
        end: str | pd.Timestamp | None = None,
        indicator_specs: Iterable[IndicatorSpec] | None = None,
    ) -> "MarketChartBuilder":
        frame = pd.DataFrame(
            {
                "open_time": [c.ts for c in market.candles],
                "open": [float(c.open) for c in market.candles],
                "high": [float(c.high) for c in market.candles],
                "low": [float(c.low) for c in market.candles],
                "close": [float(c.close) for c in market.candles],
                "volume": [float(c.volume) if c.volume is not None else 0.0 for c in market.candles],
            }
        )
        return cls(
            frame=frame,
            symbol=market.symbol,
            base_timeframe=market.timeframe,
            timeframe=timeframe or market.timeframe,
            start=start,
            end=end,
            indicator_specs=indicator_specs,
        )

    @classmethod
    def from_file(
        cls,
        path: str | Path,
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
        target_timeframe: str | None = None,
        start: str | pd.Timestamp | None = None,
        end: str | pd.Timestamp | None = None,
        indicator_specs: Iterable[IndicatorSpec] | None = None,
    ) -> "MarketChartBuilder":
        market = FileMarketAdapter().load_market_frame(path, symbol=symbol, timeframe=timeframe)
        return cls.from_market_frame(
            market,
            timeframe=target_timeframe or market.timeframe,
            start=start,
            end=end,
            indicator_specs=indicator_specs,
        )

    def clone(self) -> "MarketChartBuilder":
        new = self.__class__(
            frame=self.df_base.copy(),
            symbol=self.symbol,
            base_timeframe=self.base_timeframe,
            timeframe=self.timeframe,
            start=self.start,
            end=self.end,
            indicator_specs=[replace(spec) for spec in self.indicator_specs],
        )
        new.price_series = [
            SeriesSpec(series_id=series.series_id, label=series.label, points=series.points, color=series.color, axis=series.axis, metadata=series.metadata)
            for series in self.price_series
        ]
        new.panels = [
            PanelSpec(panel_id=panel.panel_id, title=panel.title, series=panel.series, metadata=panel.metadata)
            for panel in self.panels
        ]
        new.overlays = [
            OverlaySpec(overlay_id=overlay.overlay_id, kind=overlay.kind, markers=overlay.markers, metadata=overlay.metadata)
            for overlay in self.overlays
        ]
        new.chart_objects = [dict(obj) for obj in self.chart_objects]
        if "plot_ann" in self.df.columns:
            new.df["plot_ann"] = self.df["plot_ann"].apply(lambda x: [dict(item) for item in x] if isinstance(x, list) else x)
        return new

    @staticmethod
    def _to_utc_timestamp(value: str | pd.Timestamp) -> pd.Timestamp:
        ts = pd.Timestamp(value)
        if ts.tzinfo is None:
            return ts.tz_localize("UTC")
        return ts.tz_convert("UTC")

    @staticmethod
    def _normalize_base_frame(df: pd.DataFrame, *, pair: str, base_timeframe: str) -> pd.DataFrame:
        required = {"open_time", "open", "high", "low", "close"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"Raw dataframe missing columns: {sorted(missing)}")

        frame = df.copy()
        frame["open_time"] = pd.to_datetime(frame["open_time"], utc=True, errors="raise")
        frame = frame.sort_values("open_time").reset_index(drop=True)
        numeric_cols = ["open", "high", "low", "close"]
        if "volume" in frame.columns:
            numeric_cols.append("volume")
        for column in numeric_cols:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if "volume" not in frame.columns:
            frame["volume"] = 0.0
        if "symbol" not in frame.columns:
            frame["symbol"] = pair
        if "timeframe" not in frame.columns:
            frame["timeframe"] = base_timeframe
        return frame

    def _resample_klines(self, df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        if timeframe not in TIMEFRAME_RULES:
            raise ValueError(f"Unsupported timeframe: {timeframe}")

        frame = df.copy()
        frame["open_time"] = pd.to_datetime(frame["open_time"], utc=True, errors="raise")
        frame = frame.sort_values("open_time").set_index("open_time")

        if timeframe == self.base_timeframe:
            out = frame.reset_index()
        else:
            agg = {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            }
            if "symbol" in frame.columns:
                agg["symbol"] = "last"
            out = (
                frame.resample(TIMEFRAME_RULES[timeframe], label="left", closed="left")
                .agg(agg)
                .dropna(subset=["open", "high", "low", "close"])
                .reset_index()
            )

        out["timeframe"] = timeframe
        return out.reset_index(drop=True)

    def _ensure_plot_ann_column(self) -> None:
        if "plot_ann" not in self.df.columns:
            self.df["plot_ann"] = None
        self.df["plot_ann"] = self.df["plot_ann"].astype(object)

    def resolve_bar(self, value: int | str | pd.Timestamp) -> int:
        if isinstance(value, int):
            if value < 0 or value >= len(self.df):
                raise IndexError(f"Bar index out of range: {value}")
            return value
        ts = self._to_utc_timestamp(value)
        matches = self.df.index[self.df["open_time"] == ts]
        if len(matches) == 0:
            raise ValueError(f"Timestamp not found in resampled dataframe: {ts}")
        return int(matches[0])

    def resolve_containing_bar(self, value: str | pd.Timestamp) -> int:
        ts = self._to_utc_timestamp(value)
        series = pd.to_datetime(self.df["open_time"], utc=True, errors="raise")
        idx = int(series.searchsorted(ts, side="right") - 1)
        if idx < 0:
            return 0
        if idx >= len(self.df):
            return len(self.df) - 1
        return idx

    def resolve_range(self, start: int | str | pd.Timestamp, end: int | str | pd.Timestamp, *, containing: bool = False) -> tuple[int, int]:
        resolver = self.resolve_containing_bar if containing else self.resolve_bar
        left = resolver(start) if not isinstance(start, int) else self.resolve_bar(start)
        right = resolver(end) if not isinstance(end, int) else self.resolve_bar(end)
        if left > right:
            left, right = right, left
        return left, right

    def crop_by_bars(self, start_bar: int, end_bar: int) -> "MarketChartBuilder":
        left = max(0, int(start_bar))
        right = min(len(self.df) - 1, int(end_bar))
        if left > right:
            left, right = right, left
        self.df = self.df.iloc[left : right + 1].reset_index(drop=True)
        return self

    def crop_by_range(self, start: int | str | pd.Timestamp, end: int | str | pd.Timestamp, *, containing: bool = False) -> "MarketChartBuilder":
        left, right = self.resolve_range(start, end, containing=containing)
        return self.crop_by_bars(left, right)

    def add_indicator(self, spec: IndicatorSpec) -> "MarketChartBuilder":
        source = spec.source
        if source not in self.df.columns:
            raise ValueError(f"Indicator source column not found: {source}")

        col = spec.resolved_name()
        if spec.type == IndicatorType.EMA:
            if not spec.period:
                raise ValueError("EMA requires period")
            self.df[col] = self.df[source].ewm(span=spec.period, adjust=False).mean()
        elif spec.type == IndicatorType.SMA:
            if not spec.period:
                raise ValueError("SMA requires period")
            self.df[col] = self.df[source].rolling(spec.period, min_periods=1).mean()
        elif spec.type == IndicatorType.ATR:
            period = spec.period or 14
            prev_close = self.df["close"].shift(1)
            tr = pd.concat(
                [
                    self.df["high"] - self.df["low"],
                    (self.df["high"] - prev_close).abs(),
                    (self.df["low"] - prev_close).abs(),
                ],
                axis=1,
            ).max(axis=1)
            self.df[col] = tr.rolling(period, min_periods=1).mean()
        elif spec.type == IndicatorType.VWAP:
            typical = (self.df["high"] + self.df["low"] + self.df["close"]) / 3.0
            vol = self.df["volume"].fillna(0)
            cum_pv = (typical * vol).cumsum()
            cum_v = vol.cumsum().replace(0, pd.NA)
            self.df[col] = (cum_pv / cum_v).astype(float)
        else:
            raise ValueError(f"Unsupported indicator type: {spec.type}")

        self.indicator_specs.append(spec)
        return self

    def add_indicators(self, specs: Iterable[IndicatorSpec]) -> "MarketChartBuilder":
        for spec in specs:
            self.add_indicator(spec)
        return self

    def add_ema(self, period: int, *, source: str = "close", color: str | None = None) -> "MarketChartBuilder":
        return self.add_indicator(IndicatorSpec(type=IndicatorType.EMA, period=period, source=source, color=color))

    def add_sma(self, period: int, *, source: str = "close", color: str | None = None) -> "MarketChartBuilder":
        return self.add_indicator(IndicatorSpec(type=IndicatorType.SMA, period=period, source=source, color=color))

    def add_atr(self, period: int = 14, *, panel: str = "price", color: str | None = None) -> "MarketChartBuilder":
        return self.add_indicator(IndicatorSpec(type=IndicatorType.ATR, period=period, panel=panel, color=color))

    def add_vwap(self, *, color: str | None = None) -> "MarketChartBuilder":
        return self.add_indicator(IndicatorSpec(type=IndicatorType.VWAP, color=color))

    def _append_bar_annotation(self, idx: int, ann: dict[str, object]) -> None:
        current = self.df.at[idx, "plot_ann"]
        if current is None or (isinstance(current, float) and pd.isna(current)):
            self.df.at[idx, "plot_ann"] = [ann]
        elif isinstance(current, list):
            current.append(ann)
        else:
            self.df.at[idx, "plot_ann"] = [current, ann]

    def add_mark(
        self,
        bar: int | str | pd.Timestamp,
        *,
        mark_type: MarkType,
        text: str | None = None,
        color: str | None = None,
        alpha: float | None = None,
        containing: bool = False,
        **extra: object,
    ) -> "MarketChartBuilder":
        idx = self.resolve_containing_bar(bar) if containing and not isinstance(bar, int) else self.resolve_bar(bar)
        ann: dict[str, object] = {"type": mark_type.value}
        if text is not None:
            ann["text"] = text
        if color is not None:
            ann["color"] = color
        if alpha is not None:
            ann["alpha"] = alpha
        ann.update(extra)
        self._append_bar_annotation(idx, ann)
        return self

    def add_range(
        self,
        start_bar: int | str | pd.Timestamp,
        end_bar: int | str | pd.Timestamp,
        *,
        text: str | None = None,
        color: str = "#dcfce7",
        alpha: float = 0.22,
        containing: bool = False,
    ) -> "MarketChartBuilder":
        left, right = self.resolve_range(start_bar, end_bar, containing=containing)
        for idx in range(left, right + 1):
            self._append_bar_annotation(
                idx,
                {"type": MarkType.BG.value, "text": text, "color": color, "alpha": alpha},
            )
        return self

    def add_hline(
        self,
        price: float,
        *,
        text: str | None = None,
        color: str = "#f59e0b",
        alpha: float = 0.9,
        linestyle: str = "--",
        linewidth: float = 1.0,
    ) -> "MarketChartBuilder":
        self.chart_objects.append(
            {
                "type": ChartObjectType.HLINE.value,
                "price": float(price),
                "text": text,
                "color": color,
                "alpha": alpha,
                "linestyle": linestyle,
                "linewidth": linewidth,
            }
        )
        return self

    def add_zone(
        self,
        *,
        low: float,
        high: float,
        start_bar: int | str | pd.Timestamp | None = None,
        end_bar: int | str | pd.Timestamp | None = None,
        text: str | None = None,
        color: str = "#fde68a",
        alpha: float = 0.15,
        extend_right: bool = False,
        containing: bool = False,
    ) -> "MarketChartBuilder":
        resolver = self.resolve_containing_bar if containing else self.resolve_bar
        start_idx = 0 if start_bar is None else (resolver(start_bar) if not isinstance(start_bar, int) else self.resolve_bar(start_bar))
        end_idx = (len(self.df) - 1) if end_bar is None else (resolver(end_bar) if not isinstance(end_bar, int) else self.resolve_bar(end_bar))
        if start_idx > end_idx:
            start_idx, end_idx = end_idx, start_idx
        self.chart_objects.append(
            {
                "type": ChartObjectType.ZONE.value,
                "low": float(low),
                "high": float(high),
                "start_idx": start_idx,
                "end_idx": end_idx,
                "text": text,
                "color": color,
                "alpha": alpha,
                "extend_right": bool(extend_right),
            }
        )
        return self

    def add_overlay(self, overlay: OverlaySpec) -> "MarketChartBuilder":
        self.overlays.append(overlay)
        return self

    def add_marker(
        self,
        *,
        ts: str | pd.Timestamp,
        label: str,
        value: float | None = None,
        kind: str = "marker",
        color: str | None = None,
        overlay_id: str = "custom",
    ) -> "MarketChartBuilder":
        marker = Marker(ts=self._to_utc_timestamp(ts).to_pydatetime(), label=label, value=value, kind=kind, color=color)
        self.overlays.append(OverlaySpec(overlay_id=f"{overlay_id}-{len(self.overlays)}", kind=kind, markers=(marker,)))
        return self

    def add_price_series(self, series: SeriesSpec) -> "MarketChartBuilder":
        self.price_series.append(series)
        return self

    def add_price_series_from_column(
        self,
        column: str,
        *,
        label: str | None = None,
        color: str | None = None,
        series_id: str | None = None,
    ) -> "MarketChartBuilder":
        if column not in self.df.columns:
            raise ValueError(f"Price-series column not found: {column}")
        points = tuple(
            SeriesPoint(ts=row.open_time.to_pydatetime(), value=float(getattr(row, column)))
            for row in self.df[["open_time", column]].itertuples(index=False)
            if pd.notna(getattr(row, column))
        )
        return self.add_price_series(
            SeriesSpec(
                series_id=series_id or column,
                label=label or column,
                points=points,
                color=color,
            )
        )

    def add_panel(self, panel: PanelSpec) -> "MarketChartBuilder":
        self.panels.append(panel)
        return self

    def add_panel_series(
        self,
        *,
        panel_id: str,
        title: str,
        series_id: str,
        label: str,
        values: Sequence[float],
        timestamps: Sequence[str | pd.Timestamp] | None = None,
        color: str | None = None,
    ) -> "MarketChartBuilder":
        ts_values = timestamps or list(self.df["open_time"])
        if len(ts_values) != len(values):
            raise ValueError("timestamps and values must have the same length")
        points = tuple(
            SeriesPoint(ts=self._to_utc_timestamp(ts).to_pydatetime(), value=float(value))
            for ts, value in zip(ts_values, values, strict=True)
            if pd.notna(value)
        )
        return self._append_panel_series(
            panel_id=panel_id,
            title=title,
            series=SeriesSpec(series_id=series_id, label=label, points=points, color=color),
        )

    def add_panel_series_from_column(
        self,
        column: str,
        *,
        panel_id: str,
        title: str,
        label: str | None = None,
        color: str | None = None,
        series_id: str | None = None,
    ) -> "MarketChartBuilder":
        if column not in self.df.columns:
            raise ValueError(f"Panel-series column not found: {column}")
        return self.add_panel_series(
            panel_id=panel_id,
            title=title,
            series_id=series_id or column,
            label=label or column,
            values=[float(value) if pd.notna(value) else float("nan") for value in self.df[column]],
            timestamps=list(self.df["open_time"]),
            color=color,
        )

    def _append_panel_series(self, *, panel_id: str, title: str, series: SeriesSpec) -> "MarketChartBuilder":
        for idx, panel in enumerate(self.panels):
            if panel.panel_id == panel_id:
                self.panels[idx] = PanelSpec(panel_id=panel.panel_id, title=panel.title, series=panel.series + (series,), metadata=panel.metadata)
                return self
        self.panels.append(PanelSpec(panel_id=panel_id, title=title, series=(series,)))
        return self

    def get_frame(self) -> pd.DataFrame:
        return self.df.copy()

