from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd
from matplotlib import transforms as mtransforms
from matplotlib.patches import Rectangle

from qvisus.config.themes import get_theme
from qvisus.contracts.overlays import OverlaySpec
from qvisus.contracts.panels import PanelSpec, SeriesSpec

from .builder import MarketChartBuilder
from .types import ChartObjectType, IndicatorSpec, IndicatorType, MarkType


class MatplotlibChartRenderer:
    def render(
        self,
        builder: MarketChartBuilder,
        *,
        output_path: str | Path | None = None,
        show: bool = False,
        title: str | None = None,
        theme: str = "dark",
        volume_panel: bool = True,
        volatility_panel: bool = True,
        delta_panel: bool = False,
        volatility_window: int = 20,
        volume_window: int = 20,
        volume_spike_ratio: float = 1.8,
        delta_smooth_window: int = 5,
        figsize: tuple[int, int] | None = None,
        dpi: int = 170,
        show_legends: bool = False,
    ):
        theme_spec = get_theme(theme)
        return self.plot(
            builder.get_frame(),
            symbol=builder.symbol,
            title=title,
            output_path=output_path,
            show=show,
            theme_spec=theme_spec,
            volume_panel=volume_panel,
            volatility_panel=volatility_panel,
            delta_panel=delta_panel,
            volatility_window=volatility_window,
            volume_window=volume_window,
            volume_spike_ratio=volume_spike_ratio,
            delta_smooth_window=delta_smooth_window,
            figsize=figsize,
            dpi=dpi,
            indicator_specs=builder.indicator_specs,
            chart_objects=builder.chart_objects,
            show_legends=show_legends,
            overlays=tuple(builder.overlays),
            custom_panels=tuple(builder.panels),
            price_series=tuple(builder.price_series),
        )

    @classmethod
    def plot(
        cls,
        df: pd.DataFrame,
        *,
        symbol: str | None = None,
        output_path: str | Path | None = None,
        show: bool = False,
        title: str | None = None,
        theme_spec=None,
        volume_panel: bool = True,
        volatility_panel: bool = True,
        delta_panel: bool = False,
        volatility_window: int = 20,
        volume_window: int = 20,
        volume_spike_ratio: float = 1.8,
        delta_smooth_window: int = 5,
        figsize: tuple[int, int] | None = None,
        dpi: int = 170,
        indicator_specs: list[IndicatorSpec] | None = None,
        chart_objects: list[dict[str, object]] | None = None,
        show_legends: bool = False,
        overlays: tuple[OverlaySpec, ...] = (),
        custom_panels: tuple[PanelSpec, ...] = (),
        price_series: tuple[SeriesSpec, ...] = (),
    ):
        frame = cls._prepare_frame(df)
        if frame.empty:
            raise ValueError("Input dataframe is empty after preparation.")

        frame = cls._build_indicator_frame(
            frame=frame,
            zero_price=float(frame["close"].iloc[0]),
            volatility_window=volatility_window,
            volume_window=volume_window,
            volume_spike_ratio=volume_spike_ratio,
            delta_smooth_window=delta_smooth_window,
        )

        fixed_panels = []
        if volatility_panel:
            fixed_panels.append("volatility")
        if volume_panel:
            fixed_panels.append("volume")
        if delta_panel:
            fixed_panels.append("delta")

        panel_names = ["price"] + fixed_panels + [panel.panel_id for panel in custom_panels]
        height_ratios = [4.5]
        for name in fixed_panels:
            if name == "volatility":
                height_ratios.append(1.3)
            elif name == "volume":
                height_ratios.append(1.5)
            else:
                height_ratios.append(1.4)
        height_ratios.extend([1.35 for _ in custom_panels])

        if figsize is None:
            figsize = {1: (16, 7), 2: (16, 9), 3: (16, 11), 4: (16, 12)}.get(len(panel_names), (16, 12 + (len(panel_names) - 4) * 1.6))

        import matplotlib.pyplot as plt
        if not show:
            plt.switch_backend("Agg")

        fig, axes = plt.subplots(
            len(panel_names),
            1,
            figsize=figsize,
            sharex=True,
            constrained_layout=True,
            gridspec_kw={"height_ratios": height_ratios, "hspace": 0.06},
        )

        fig.patch.set_facecolor(theme_spec.background)
        axes_list = [axes] if len(panel_names) == 1 else list(axes)
        ax_map = {name: ax for name, ax in zip(panel_names, axes_list)}
        for ax in axes_list:
            ax.set_facecolor(theme_spec.paper)
            for spine in ax.spines.values():
                spine.set_color(theme_spec.grid)
            ax.tick_params(colors=theme_spec.text)
            ax.yaxis.label.set_color(theme_spec.text)
            ax.xaxis.label.set_color(theme_spec.text)
            ax.title.set_color(theme_spec.text)

        cls._plot_price_background_annotations(ax_map["price"], frame)
        if chart_objects:
            cls._plot_chart_objects(ax_map["price"], frame, chart_objects, theme_spec=theme_spec)
        cls._plot_candles(ax_map["price"], frame, theme_spec=theme_spec)
        cls._plot_indicator_overlays(ax_map["price"], frame, indicator_specs or [], theme_spec=theme_spec)
        cls._plot_price_series(ax_map["price"], frame, price_series, theme_spec=theme_spec)
        cls._plot_overlay_markers(ax_map["price"], frame, overlays, theme_spec=theme_spec)
        cls._add_price_headroom(ax_map["price"])
        cls._plot_bar_annotations(ax_map["price"], frame, theme_spec=theme_spec)
        cls._plot_range_annotations(ax_map["price"], frame, theme_spec=theme_spec)
        ax_map["price"].set_ylabel("Price")
        ax_map["price"].grid(axis="y", alpha=0.18, color=theme_spec.grid)

        if show_legends:
            cls._legend_if_needed(ax_map["price"], loc="upper left", fontsize=8, ncol=3)

        if volatility_panel:
            cls._plot_volatility_panel(ax=ax_map["volatility"], frame=frame, volatility_window=volatility_window, theme_spec=theme_spec)
            ax_map["volatility"].set_ylabel("Vol %")
            ax_map["volatility"].grid(axis="y", alpha=0.16, color=theme_spec.grid)

        if volume_panel:
            cls._plot_volume_panel(
                ax=ax_map["volume"],
                frame=frame,
                volume_window=volume_window,
                volume_spike_ratio=volume_spike_ratio,
                theme_spec=theme_spec,
            )
            ax_map["volume"].set_ylabel("Volume")
            ax_map["volume"].grid(axis="y", alpha=0.16, color=theme_spec.grid)

        if delta_panel:
            cls._plot_delta_panel(ax=ax_map["delta"], frame=frame, theme_spec=theme_spec)
            ax_map["delta"].set_ylabel("Diff %/bar")
            ax_map["delta"].grid(axis="y", alpha=0.16, color=theme_spec.grid)

        for panel in custom_panels:
            cls._plot_custom_panel(ax_map[panel.panel_id], frame=frame, panel=panel, theme_spec=theme_spec)
            ax_map[panel.panel_id].set_ylabel(panel.title)
            ax_map[panel.panel_id].grid(axis="y", alpha=0.16, color=theme_spec.grid)

        ax_map["price"].set_title(title or cls._build_title(frame=frame, symbol=symbol), color=theme_spec.text)
        positions = cls.tick_positions(len(frame))
        labels = [frame.iloc[pos]["open_time"].strftime("%m-%d %H:%M") for pos in positions]
        axes_list[-1].set_xticks(positions)
        axes_list[-1].set_xticklabels(labels, rotation=35, ha="right", color=theme_spec.text)
        fig.canvas.draw()

        if output_path is not None:
            target = Path(output_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(target, dpi=dpi, facecolor=fig.get_facecolor())

        if show:
            plt.show()
        else:
            plt.close(fig)

        return fig, axes_list

    @classmethod
    def _prepare_frame(cls, df: pd.DataFrame) -> pd.DataFrame:
        frame = df.copy()
        required = {"open_time", "open", "high", "low", "close"}
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"Missing required columns: {sorted(missing)}")
        frame["open_time"] = pd.to_datetime(frame["open_time"], utc=True, errors="raise")
        frame = frame.sort_values("open_time").reset_index(drop=True)
        numeric_cols = ["open", "high", "low", "close"]
        if "volume" in frame.columns:
            numeric_cols.append("volume")
        for column in numeric_cols:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        if "volume" not in frame.columns:
            frame["volume"] = 0.0
        return frame

    @classmethod
    def _build_indicator_frame(
        cls,
        *,
        frame: pd.DataFrame,
        zero_price: float,
        volatility_window: int,
        volume_window: int,
        volume_spike_ratio: float,
        delta_smooth_window: int,
    ) -> pd.DataFrame:
        out = frame.copy().reset_index(drop=True)
        previous_close = out["close"].shift(1)
        true_range = pd.concat(
            [
                out["high"] - out["low"],
                (out["high"] - previous_close).abs(),
                (out["low"] - previous_close).abs(),
            ],
            axis=1,
        ).max(axis=1)
        close_base = out["close"].where(out["close"] != 0)
        return_pct = out["close"].pct_change().fillna(0) * 100.0
        min_periods = max(2, min(5, volatility_window))

        out["close_return_pct"] = return_pct
        out["local_volatility"] = return_pct.rolling(volatility_window, min_periods=min_periods).std().fillna(0)
        out["local_volatility_baseline"] = out["local_volatility"].rolling(volatility_window, min_periods=1).mean()
        out["atr"] = true_range.rolling(14, min_periods=1).mean()
        out["atr_pct"] = ((out["atr"] / close_base) * 100.0).fillna(0)
        out["volume_avg"] = out["volume"].rolling(volume_window, min_periods=1).mean()
        out["volume_ratio"] = (out["volume"] / out["volume_avg"].where(out["volume_avg"] != 0)).fillna(0)
        out["is_volume_spike"] = out["volume_ratio"] >= volume_spike_ratio
        out["diff_pct"] = ((out["close"] / zero_price) - 1.0) * 100.0
        out["diff_velocity"] = out["diff_pct"].diff().fillna(0)
        out["diff_velocity_smooth"] = out["diff_velocity"].rolling(delta_smooth_window, min_periods=1).mean()
        return out

    @staticmethod
    def _nearest_index(frame: pd.DataFrame, ts) -> int | None:
        series = pd.to_datetime(frame["open_time"], utc=True, errors="raise")
        idx = int(series.searchsorted(pd.Timestamp(ts), side="right") - 1)
        if idx < 0 or idx >= len(frame):
            return None
        return idx

    @classmethod
    def _plot_candles(cls, ax, frame: pd.DataFrame, *, theme_spec) -> None:
        candle_width = 0.62
        for index, candle in frame.iterrows():
            rising = float(candle["close"]) >= float(candle["open"])
            color = theme_spec.positive if rising else theme_spec.negative
            ax.vlines(index, float(candle["low"]), float(candle["high"]), color=color, linewidth=0.8)
            body_bottom = min(float(candle["open"]), float(candle["close"]))
            body_height = abs(float(candle["close"] - candle["open"]))
            if body_height == 0:
                ax.hlines(float(candle["open"]), index - candle_width / 2, index + candle_width / 2, color=color, linewidth=1.0)
                continue
            body = Rectangle((index - candle_width / 2, body_bottom), candle_width, body_height, facecolor=color, edgecolor=color, linewidth=0.8)
            ax.add_patch(body)

    @classmethod
    def _plot_indicator_overlays(cls, ax, frame: pd.DataFrame, indicator_specs: Iterable[IndicatorSpec], *, theme_spec) -> None:
        default_colors = {
            IndicatorType.EMA.value: theme_spec.accent,
            IndicatorType.SMA.value: "#8b5cf6",
            IndicatorType.ATR.value: "#f59e0b",
            IndicatorType.VWAP.value: "#14b8a6",
        }
        for spec in indicator_specs:
            if spec.panel != "price":
                continue
            col = spec.resolved_name()
            if col not in frame.columns:
                continue
            color = spec.color or default_colors.get(spec.type.value, theme_spec.accent)
            ax.plot(frame.index, frame[col], linewidth=spec.linewidth, alpha=spec.alpha, color=color, label=col.upper())

    @classmethod
    def _plot_price_series(cls, ax, frame: pd.DataFrame, series_specs: tuple[SeriesSpec, ...], *, theme_spec) -> None:
        for series in series_specs:
            points = []
            for point in series.points:
                idx = cls._nearest_index(frame, point.ts)
                if idx is None:
                    continue
                points.append((idx, float(point.value)))
            if not points:
                continue
            x, y = zip(*points, strict=True)
            ax.plot(x, y, linewidth=1.2, alpha=0.95, color=series.color or theme_spec.accent, label=series.label)

    @classmethod
    def _plot_overlay_markers(cls, ax, frame: pd.DataFrame, overlays: tuple[OverlaySpec, ...], *, theme_spec) -> None:
        for overlay in overlays:
            x_values: list[int] = []
            y_values: list[float] = []
            colors: list[str] = []
            texts: list[str] = []
            for marker in overlay.markers:
                idx = cls._nearest_index(frame, marker.ts)
                if idx is None:
                    continue
                x_values.append(idx)
                if marker.value is not None:
                    y_values.append(float(marker.value))
                else:
                    y_values.append(float(frame.iloc[idx]["close"]))
                colors.append(marker.color or theme_spec.accent)
                texts.append(marker.label)
            if not x_values:
                continue
            ax.scatter(x_values, y_values, color=colors, s=46, zorder=6, edgecolors=theme_spec.paper, linewidths=0.8)
            for x, y, text, color in zip(x_values, y_values, texts, colors, strict=True):
                ax.text(
                    x,
                    y,
                    text,
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    fontweight="bold",
                    color=color,
                    bbox={"boxstyle": "round,pad=0.18", "facecolor": theme_spec.paper, "edgecolor": "none", "alpha": 0.74},
                    clip_on=False,
                    zorder=7,
                )

    @classmethod
    def _plot_price_background_annotations(cls, ax, frame: pd.DataFrame) -> None:
        for run in cls._collect_background_runs(frame):
            ax.axvspan(run["start_idx"], run["end_idx"], color=run["color"], alpha=run["alpha"])

    @classmethod
    def _iter_bar_annotations(cls, frame: pd.DataFrame):
        if "plot_ann" not in frame.columns:
            return
        for idx, ann_value in frame["plot_ann"].items():
            if not ann_value:
                continue
            anns = ann_value if isinstance(ann_value, list) else [ann_value]
            yield int(idx), anns

    @classmethod
    def _plot_bar_annotations(cls, ax, frame: pd.DataFrame, *, theme_spec) -> None:
        if frame.empty:
            return
        price_range = float(frame["high"].max() - frame["low"].min())
        y_offset = price_range * 0.02 if price_range > 0 else max(float(frame["close"].iloc[-1]) * 0.005, 1e-12)
        for idx, anns in cls._iter_bar_annotations(frame):
            row = frame.iloc[idx]
            for ann in anns:
                ann_type = ann.get("type")
                color = str(ann.get("color", theme_spec.accent))
                text = ann.get("text")
                if ann_type == MarkType.VLINE.value:
                    ax.axvline(idx, color=color, linestyle="--", linewidth=0.9, alpha=float(ann.get("alpha", 0.85)))
                if ann_type == MarkType.BAR_LABEL.value and text:
                    ax.text(
                        idx,
                        float(row["high"]) + y_offset,
                        str(text),
                        ha="center",
                        va="bottom",
                        fontsize=9,
                        fontweight="bold",
                        color=color,
                        bbox={"boxstyle": "round,pad=0.18", "facecolor": theme_spec.paper, "edgecolor": "none", "alpha": 0.74},
                        clip_on=False,
                        zorder=6,
                    )

    @classmethod
    def _plot_range_annotations(cls, ax, frame: pd.DataFrame, *, theme_spec) -> None:
        for run in cls._collect_background_runs(frame):
            text = run["text"]
            if not text:
                continue
            mid_x = (run["start_idx"] + run["end_idx"]) / 2
            ax.annotate(
                str(text),
                xy=(mid_x, 1.0),
                xycoords=mtransforms.blended_transform_factory(ax.transData, ax.transAxes),
                xytext=(0, -10),
                textcoords="offset points",
                ha="center",
                va="top",
                fontsize=8,
                fontweight="semibold",
                color=run["text_color"],
                bbox={"boxstyle": "round,pad=0.18", "facecolor": theme_spec.paper, "edgecolor": "none", "alpha": 0.68},
                annotation_clip=False,
                zorder=5,
            )

    @classmethod
    def _collect_background_runs(cls, frame: pd.DataFrame) -> list[dict]:
        runs: list[dict] = []
        active: dict[tuple[str | None, str, float], dict] = {}
        for idx, anns in cls._iter_bar_annotations(frame):
            bg_keys_this_idx: set[tuple[str | None, str, float]] = set()
            for ann in anns:
                if ann.get("type") != MarkType.BG.value:
                    continue
                text = ann.get("text")
                color = str(ann.get("color", "#dcfce7"))
                alpha = float(ann.get("alpha", 0.22))
                key = (text, color, alpha)
                bg_keys_this_idx.add(key)
                if key in active and active[key]["end_idx"] == idx - 0.5:
                    active[key]["end_idx"] = idx
                    continue
                run = {"start_idx": idx - 0.5, "end_idx": idx + 0.5, "text": text, "color": color, "alpha": alpha, "text_color": ann.get("text_color", "#0f172a")}
                active[key] = run
                runs.append(run)
            stale_keys = [key for key, run in active.items() if key not in bg_keys_this_idx and run["end_idx"] < idx - 0.5]
            for key in stale_keys:
                active.pop(key, None)
            for key in bg_keys_this_idx:
                if key in active:
                    active[key]["end_idx"] = idx + 0.5
        return runs

    @classmethod
    def _plot_chart_objects(cls, ax, frame: pd.DataFrame, chart_objects: list[dict[str, object]], *, theme_spec) -> None:
        last_idx = len(frame) - 1
        for obj in chart_objects:
            obj_type = obj.get("type")
            color = str(obj.get("color", theme_spec.accent))
            alpha = float(obj.get("alpha", 0.9))
            text = obj.get("text")
            if obj_type == ChartObjectType.HLINE.value:
                price = float(obj["price"])
                ax.axhline(price, color=color, linestyle=str(obj.get("linestyle", "--")), linewidth=float(obj.get("linewidth", 1.0)), alpha=alpha)
                if text:
                    cls._draw_right_edge_label(ax=ax, y=price, text=str(text), color=color, theme_spec=theme_spec)
            elif obj_type == ChartObjectType.ZONE.value:
                x0 = int(obj.get("start_idx", 0)) - 0.5
                x1 = last_idx + 0.5 if obj.get("extend_right") else int(obj.get("end_idx", last_idx)) + 0.5
                y0 = float(obj["low"])
                y1 = float(obj["high"])
                rect = Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=color, edgecolor=color, linewidth=1.0, alpha=float(obj.get("alpha", 0.15)))
                ax.add_patch(rect)
                if text:
                    ax.text(
                        (x0 + x1) / 2,
                        (y0 + y1) / 2,
                        str(text),
                        ha="center",
                        va="center",
                        fontsize=8,
                        fontweight="semibold",
                        color=theme_spec.text,
                        bbox={"boxstyle": "round,pad=0.18", "facecolor": theme_spec.paper, "edgecolor": "none", "alpha": 0.6},
                    )

    @classmethod
    def _plot_volatility_panel(cls, *, ax, frame: pd.DataFrame, volatility_window: int, theme_spec) -> None:
        ax.plot(frame.index, frame["local_volatility"], color=theme_spec.accent, linewidth=1.2, label=f"Local Vol {volatility_window}")
        ax.plot(frame.index, frame["atr_pct"], color="#f59e0b", linewidth=1.0, alpha=0.9, label="ATR% 14")
        ax.plot(frame.index, frame["local_volatility_baseline"], color=theme_spec.muted, linewidth=1.0, alpha=0.85, label="Vol Baseline")

    @classmethod
    def _plot_volume_panel(cls, *, ax, frame: pd.DataFrame, volume_window: int, volume_spike_ratio: float, theme_spec) -> None:
        volume_colors = ["#f59e0b" if is_spike else theme_spec.muted for is_spike in frame["is_volume_spike"]]
        ax.bar(frame.index, frame["volume"], color=volume_colors, width=0.82, label="Volume")
        ax.plot(frame.index, frame["volume_avg"], color=theme_spec.accent, linewidth=1.1, label=f"Volume Avg {volume_window}")
        ax.plot(frame.index, frame["volume_avg"] * volume_spike_ratio, color=theme_spec.negative, linestyle="--", linewidth=0.9, alpha=0.85, label=f"Spike {volume_spike_ratio:.1f}x")

    @classmethod
    def _plot_delta_panel(cls, *, ax, frame: pd.DataFrame, theme_spec) -> None:
        velocity_colors = [theme_spec.positive if value >= 0 else theme_spec.negative for value in frame["diff_velocity"]]
        ax.bar(frame.index, frame["diff_velocity"], color=velocity_colors, width=0.82, alpha=0.45, label="Delta Diff")
        ax.plot(frame.index, frame["diff_velocity_smooth"], color="#7c3aed", linewidth=1.3, label="Smoothed Delta")
        ax.axhline(0.0, color=theme_spec.grid, linewidth=0.9)

    @classmethod
    def _plot_custom_panel(cls, ax, *, frame: pd.DataFrame, panel: PanelSpec, theme_spec) -> None:
        palette = [theme_spec.accent, theme_spec.positive, theme_spec.negative, "#8b5cf6", "#f59e0b", "#0ea5e9"]
        for idx, series in enumerate(panel.series):
            x_values = []
            y_values = []
            for point in series.points:
                bar_idx = cls._nearest_index(frame, point.ts)
                if bar_idx is None:
                    continue
                x_values.append(bar_idx)
                y_values.append(float(point.value))
            if not x_values:
                continue
            ax.plot(x_values, y_values, linewidth=1.2, alpha=0.95, color=series.color or palette[idx % len(palette)], label=series.label)
        cls._legend_if_needed(ax, loc="upper left", fontsize=8, ncol=3)

    @staticmethod
    def tick_positions(size: int, steps: int = 8) -> list[int]:
        if size <= 1:
            return [0]
        interval = max(1, size // steps)
        positions = list(range(0, size, interval))
        if positions[-1] != size - 1:
            positions.append(size - 1)
        return positions

    @staticmethod
    def _legend_if_needed(ax, **kwargs) -> None:
        handles, labels = ax.get_legend_handles_labels()
        pairs = [(handle, label) for handle, label in zip(handles, labels) if label and not label.startswith("_")]
        if not pairs:
            return
        legend_handles, legend_labels = zip(*pairs)
        ax.legend(legend_handles, legend_labels, **kwargs)

    @staticmethod
    def _add_price_headroom(ax, top_ratio: float = 0.05) -> None:
        ymin, ymax = ax.get_ylim()
        if not pd.notna(ymin) or not pd.notna(ymax) or ymax <= ymin:
            return
        ax.set_ylim(ymin, ymax + ((ymax - ymin) * top_ratio))

    @staticmethod
    def _draw_right_edge_label(*, ax, y: float, text: str, color: str, theme_spec) -> None:
        edge_transform = mtransforms.blended_transform_factory(ax.transAxes, ax.transData)
        ax.annotate(
            text,
            xy=(1.0, y),
            xycoords=edge_transform,
            xytext=(-4, 1),
            textcoords="offset points",
            ha="right",
            va="bottom",
            fontsize=8,
            color=color,
            bbox={"boxstyle": "round,pad=0.18", "facecolor": theme_spec.paper, "edgecolor": "none", "alpha": 0.7},
            annotation_clip=False,
            zorder=5,
        )

    @staticmethod
    def _build_title(*, frame: pd.DataFrame, symbol: str | None) -> str:
        sym = symbol or (str(frame["symbol"].iloc[0]) if "symbol" in frame.columns else "MARKET")
        tf = str(frame["timeframe"].iloc[0]) if "timeframe" in frame.columns else "?"
        start = frame["open_time"].iloc[0].strftime("%Y-%m-%d %H:%M")
        end = frame["open_time"].iloc[-1].strftime("%Y-%m-%d %H:%M")
        return f"{sym} {tf} | {start} -> {end}"
