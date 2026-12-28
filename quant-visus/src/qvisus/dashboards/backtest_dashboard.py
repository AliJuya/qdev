from __future__ import annotations

from decimal import Decimal

from qvisus.components.drawdown import drawdown_component
from qvisus.components.equity_curve import equity_curve_component
from qvisus.components.metric_card import metric_card_component
from qvisus.components.table import table_component
from qvisus.contracts.panels import PanelSpec, SeriesPoint, SeriesSpec
from qvisus.contracts.runs import BacktestSummary, RunArtifactSet
from qvisus.core.ids import slugify
from qvisus.core.layout import GridItem, GridLayoutSpec
from qvisus.core.specs import DashboardSpec
from qvisus.core.time import parse_datetime
from qvisus.utils.formatting import format_decimal


def _equity_panel(artifacts: RunArtifactSet) -> PanelSpec:
    return PanelSpec(
        panel_id="equity-curve",
        title="Equity Curve",
        series=(
            SeriesSpec(
                series_id="equity",
                label="Equity",
                points=tuple(SeriesPoint(ts=parse_datetime(ts), value=equity) for ts, equity, _ in artifacts.equity_curve),
                color="#4fd1c5",
            ),
        ),
    )


def _drawdown_panel(artifacts: RunArtifactSet) -> PanelSpec:
    peak = Decimal("0")
    points: list[SeriesPoint] = []
    for ts, equity, _ in artifacts.equity_curve:
        if equity > peak:
            peak = equity
        drawdown = peak - equity
        points.append(SeriesPoint(ts=parse_datetime(ts), value=drawdown))
    return PanelSpec(
        panel_id="drawdown-curve",
        title="Drawdown",
        series=(SeriesSpec(series_id="drawdown", label="Drawdown", points=tuple(points), color="#ff6b6b"),),
    )


def build_backtest_dashboard(artifacts: RunArtifactSet) -> DashboardSpec:
    summary = artifacts.summary or BacktestSummary(
        starting_equity=Decimal("0"),
        ending_equity=Decimal("0"),
        pnl=Decimal("0"),
        trade_count=len(artifacts.trades),
    )
    trade_rows = tuple(
        {
            "trade_id": trade.trade_id,
            "symbol": trade.symbol,
            "side": trade.side,
            "entry_ts": trade.entry_ts.isoformat(),
            "exit_ts": trade.exit_ts.isoformat(),
            "realized_pnl": format_decimal(trade.realized_pnl),
            "fees_paid": format_decimal(trade.fees_paid),
        }
        for trade in artifacts.trades
    )
    components = (
        metric_card_component(component_id="ending-equity", label="Ending Equity", value=format_decimal(summary.ending_equity)),
        metric_card_component(component_id="pnl", label="PnL", value=format_decimal(summary.pnl)),
        metric_card_component(component_id="trade-count", label="Trades", value=summary.trade_count),
        metric_card_component(component_id="max-dd", label="Max Drawdown", value=format_decimal(summary.max_drawdown)),
        equity_curve_component(component_id="equity-curve", panel=_equity_panel(artifacts)),
        drawdown_component(component_id="drawdown-curve", panel=_drawdown_panel(artifacts)),
        table_component(
            component_id="trade-table",
            title="Trades",
            columns=("trade_id", "symbol", "side", "entry_ts", "exit_ts", "realized_pnl", "fees_paid"),
            rows=trade_rows,
        ),
    )
    layout = GridLayoutSpec(
        items=(
            GridItem(component_id="ending-equity", width=3),
            GridItem(component_id="pnl", width=3),
            GridItem(component_id="trade-count", width=3),
            GridItem(component_id="max-dd", width=3),
            GridItem(component_id="equity-curve", width=12),
            GridItem(component_id="drawdown-curve", width=12),
            GridItem(component_id="trade-table", width=12),
        ),
    )
    return DashboardSpec(
        dashboard_id=f"backtest-dashboard-{slugify(artifacts.manifest.run_id)}",
        title=f"Backtest Dashboard: {artifacts.manifest.run_id}",
        components=components,
        layout=layout,
        metadata={"run_id": artifacts.manifest.run_id},
    )

