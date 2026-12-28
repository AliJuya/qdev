from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from qvisus import (
    IndicatorSpec,
    IndicatorType,
    MarkType,
    MarketChartBuilder,
    build_market_chart_from_file,
    render_market_chart,
    render_market_chart_from_file,
)
from qvisus.contracts.market import Candle, MarketFrame


def test_market_chart_builder_resamples_market_frame() -> None:
    market = MarketFrame(
        symbol="BTCUSDT",
        timeframe="5m",
        candles=(
            Candle(ts=datetime(2026, 1, 1, 0, 0, tzinfo=UTC), open=Decimal("99"), high=Decimal("101"), low=Decimal("98"), close=Decimal("100"), volume=Decimal("10")),
            Candle(ts=datetime(2026, 1, 1, 0, 5, tzinfo=UTC), open=Decimal("100"), high=Decimal("106"), low=Decimal("99"), close=Decimal("105"), volume=Decimal("12")),
            Candle(ts=datetime(2026, 1, 1, 0, 10, tzinfo=UTC), open=Decimal("105"), high=Decimal("111"), low=Decimal("104"), close=Decimal("110"), volume=Decimal("11")),
        ),
    )
    builder = MarketChartBuilder.from_market_frame(market, timeframe="15m")
    frame = builder.get_frame()
    assert len(frame) == 1
    assert float(frame.iloc[0]["open"]) == 99.0
    assert float(frame.iloc[0]["close"]) == 110.0


def test_render_market_chart_from_file_writes_png(sample_market_csv: Path, tmp_path: Path) -> None:
    builder = build_market_chart_from_file(sample_market_csv, symbol="BTCUSDT", timeframe="5m")
    builder.add_indicator(IndicatorSpec(type=IndicatorType.EMA, period=2, color="#f59e0b"))
    builder.add_mark("2026-01-01T00:05:00+00:00", mark_type=MarkType.BAR_LABEL, text="M", color="#8b5cf6")
    builder.add_range("2026-01-01T00:00:00+00:00", "2026-01-01T00:10:00+00:00", text="window", color="#dbeafe", alpha=0.18)
    builder.add_hline(104.0, text="ref", color="#ff6b6b")
    builder.add_zone(low=99.5, high=106.5, text="zone", color="#fde68a", alpha=0.12)
    builder.add_price_series_from_column("close", label="close-copy", color="#4fd1c5", series_id="close-copy")
    builder.add_panel_series(
        panel_id="custom",
        title="Custom Panel",
        series_id="score",
        label="score",
        values=[1.0, 2.0, 3.0],
        timestamps=[
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:05:00+00:00",
            "2026-01-01T00:10:00+00:00",
        ],
        color="#2ec27e",
    )
    target = tmp_path / "chart.png"
    result = render_market_chart(builder, output_path=target, theme="dark", volume_panel=True, volatility_panel=True, delta_panel=True)
    assert result == target
    assert target.exists()
    assert target.stat().st_size > 0


def test_render_market_chart_from_file_api_writes_png(sample_market_csv: Path, tmp_path: Path) -> None:
    target = tmp_path / "api_chart.png"
    result = render_market_chart_from_file(
        sample_market_csv,
        symbol="BTCUSDT",
        timeframe="5m",
        output_path=target,
        theme="light",
    )
    assert result == target
    assert target.exists()
    assert target.stat().st_size > 0

