from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from qvisus.components.candlestick import candlestick_component
from qvisus.contracts.market import Candle, MarketFrame
from qvisus.contracts.panels import PanelSpec, SeriesPoint, SeriesSpec
from qvisus.core.layout import GridLayoutSpec
from qvisus.core.specs import DashboardSpec
from qvisus.renderers.plotly.renderer import PlotlyRenderer


def test_candlestick_with_panels_builds_secondary_axes() -> None:
    market = MarketFrame(
        symbol="BTCUSDT",
        timeframe="5m",
        candles=(
            Candle(ts=datetime(2026, 1, 1, tzinfo=UTC), open=Decimal("1"), high=Decimal("2"), low=Decimal("1"), close=Decimal("2")),
        ),
    )
    panel = PanelSpec(
        panel_id="vol",
        title="Volume",
        series=(SeriesSpec(series_id="v", label="Volume", points=(SeriesPoint(ts=datetime(2026, 1, 1, tzinfo=UTC), value=Decimal("5")),)),),
    )
    component = candlestick_component(component_id="chart", market=market, panels=(panel,))
    dashboard = DashboardSpec(dashboard_id="d", title="D", components=(component,), layout=GridLayoutSpec())
    html = PlotlyRenderer().render(dashboard)
    assert '"yaxis2"' in html
    assert '"xaxis2"' in html

