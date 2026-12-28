from __future__ import annotations

from qvisus.components.metric_card import metric_card_component
from qvisus.components.table import table_component
from qvisus.contracts.live import VisualState
from qvisus.core.ids import slugify
from qvisus.core.layout import GridItem, GridLayoutSpec
from qvisus.core.specs import DashboardSpec
from qvisus.state.live_state import VisualStateStore
from qvisus.utils.formatting import format_decimal


def _coerce_snapshot(state: VisualStateStore | VisualState) -> VisualState:
    if isinstance(state, VisualStateStore):
        return state.snapshot()
    return state


def build_open_positions_dashboard(state: VisualStateStore | VisualState) -> DashboardSpec:
    snapshot = _coerce_snapshot(state)
    portfolio = snapshot.portfolio
    positions = snapshot.positions
    profile_id = portfolio.profile_id if portfolio is not None else (positions[0].profile_id if positions else "profile")
    title = f"Open Positions: {profile_id}"
    rows = tuple(
        {
            "symbol": position.symbol,
            "side": position.side,
            "quantity": format_decimal(position.quantity, places=6),
            "entry_price": format_decimal(position.entry_price),
            "mark_price": format_decimal(position.mark_price),
            "notional": format_decimal(position.notional),
            "unrealized_pnl": format_decimal(position.unrealized_pnl),
            "realized_pnl": format_decimal(position.realized_pnl),
            "liquidation_price": format_decimal(position.liquidation_price),
            "leverage": format_decimal(position.leverage, places=2),
            "strategy_id": position.strategy_id or "-",
            "signal_id": position.signal_id or "-",
        }
        for position in positions
    )
    venue = portfolio.venue if portfolio is not None else (positions[0].venue if positions else "-")
    account_id = portfolio.account_id if portfolio is not None else (positions[0].account_id if positions else "-")
    components = [
        metric_card_component(component_id="profile-id", label="Profile", value=profile_id, subtitle=venue),
        metric_card_component(component_id="account-id", label="Account", value=account_id),
        metric_card_component(component_id="position-count", label="Open Positions", value=len(positions)),
    ]
    if portfolio is not None:
        components.extend(
            [
                metric_card_component(component_id="equity", label="Equity", value=format_decimal(portfolio.equity)),
                metric_card_component(component_id="available-balance", label="Available", value=format_decimal(portfolio.available_balance)),
                metric_card_component(component_id="unrealized-pnl", label="Unrealized PnL", value=format_decimal(portfolio.unrealized_pnl)),
            ]
        )
    components.append(
        table_component(
            component_id="open-positions-table",
            title="Open Positions",
            columns=(
                "symbol",
                "side",
                "quantity",
                "entry_price",
                "mark_price",
                "notional",
                "unrealized_pnl",
                "realized_pnl",
                "liquidation_price",
                "leverage",
                "strategy_id",
                "signal_id",
            ),
            rows=rows,
        )
    )
    items = [
        GridItem(component_id="profile-id", width=3),
        GridItem(component_id="account-id", width=3),
        GridItem(component_id="position-count", width=3),
    ]
    if portfolio is not None:
        items.extend(
            [
                GridItem(component_id="equity", width=3),
                GridItem(component_id="available-balance", width=3),
                GridItem(component_id="unrealized-pnl", width=3),
            ]
        )
    items.append(GridItem(component_id="open-positions-table", width=12))
    return DashboardSpec(
        dashboard_id=f"open-positions-{slugify(profile_id)}",
        title=title,
        components=tuple(components),
        layout=GridLayoutSpec(items=tuple(items)),
        metadata={"profile_id": profile_id, "account_id": account_id, "venue": venue},
    )

