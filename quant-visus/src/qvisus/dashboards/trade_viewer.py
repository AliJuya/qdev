from __future__ import annotations

from decimal import Decimal

from qvisus.components.metric_card import metric_card_component
from qvisus.components.table import table_component
from qvisus.components.trade_markers import trade_overlay
from qvisus.contracts.market import MarketFrame
from qvisus.contracts.trades import TradeRecord
from qvisus.core.ids import slugify
from qvisus.core.layout import GridItem, GridLayoutSpec
from qvisus.core.specs import DashboardSpec
from qvisus.dashboards.chart_builder import build_chart
from qvisus.utils.formatting import format_decimal


def build_trade_viewer(*, trade: TradeRecord, market: MarketFrame) -> DashboardSpec:
    overlay = trade_overlay(trade)
    components = (
        metric_card_component(component_id="trade-pnl", label="Trade PnL", value=format_decimal(trade.realized_pnl)),
        metric_card_component(component_id="trade-fees", label="Fees", value=format_decimal(trade.fees_paid)),
        metric_card_component(component_id="trade-side", label="Side", value=trade.side),
        build_chart(component_id="trade-chart", market=market, overlays=(overlay,)),
        table_component(
            component_id="trade-details",
            title="Trade Details",
            columns=("field", "value"),
            rows=(
                {"field": "trade_id", "value": trade.trade_id},
                {"field": "symbol", "value": trade.symbol},
                {"field": "entry_ts", "value": trade.entry_ts.isoformat()},
                {"field": "exit_ts", "value": trade.exit_ts.isoformat()},
                {"field": "entry_price", "value": format_decimal(trade.entry_price)},
                {"field": "exit_price", "value": format_decimal(trade.exit_price)},
                {"field": "quantity", "value": format_decimal(trade.quantity, places=4)},
                {"field": "exit_reason", "value": trade.exit_reason or "-"},
                {"field": "mfe", "value": format_decimal(trade.mfe) if isinstance(trade.mfe, Decimal) else "-"},
                {"field": "mae", "value": format_decimal(trade.mae) if isinstance(trade.mae, Decimal) else "-"},
            ),
        ),
    )
    layout = GridLayoutSpec(
        items=(
            GridItem(component_id="trade-pnl", width=3),
            GridItem(component_id="trade-fees", width=3),
            GridItem(component_id="trade-side", width=3),
            GridItem(component_id="trade-chart", width=12),
            GridItem(component_id="trade-details", width=12),
        )
    )
    return DashboardSpec(
        dashboard_id=f"trade-viewer-{slugify(trade.trade_id)}",
        title=f"Trade Viewer: {trade.trade_id}",
        components=components,
        layout=layout,
        metadata={"trade_id": trade.trade_id, "symbol": trade.symbol},
    )

