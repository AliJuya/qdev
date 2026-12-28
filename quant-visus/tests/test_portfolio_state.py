from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from qvisus.contracts.events import PortfolioUpdated, PositionUpdated
from qvisus.contracts.portfolio import PortfolioSnapshot
from qvisus.contracts.positions import PositionSnapshot
from qvisus.state.live_state import VisualStateStore
from qvisus.state.reducer import reduce_event


def test_portfolio_and_positions_flow_through_reducer() -> None:
    ts = datetime(2026, 1, 1, tzinfo=UTC)
    portfolio = PortfolioSnapshot(
        ts=ts,
        profile_id="p",
        account_id="a",
        venue="sim",
        equity=Decimal("100"),
        cash=Decimal("80"),
        available_balance=Decimal("75"),
        margin_used=Decimal("20"),
        unrealized_pnl=Decimal("5"),
        realized_pnl=Decimal("1"),
        open_position_count=1,
        open_order_count=0,
        exposure_by_symbol={"BTCUSDT": Decimal("50")},
        exposure_by_strategy={},
    )
    position = PositionSnapshot(
        ts=ts,
        profile_id="p",
        account_id="a",
        venue="sim",
        symbol="BTCUSDT",
        side="LONG",
        quantity=Decimal("1"),
        entry_price=Decimal("100"),
        mark_price=Decimal("105"),
        notional=Decimal("105"),
        unrealized_pnl=Decimal("5"),
        realized_pnl=None,
        liquidation_price=None,
        margin_mode=None,
        leverage=None,
        strategy_id=None,
        signal_id=None,
        stop_loss=None,
        take_profit=None,
    )
    state = reduce_event(VisualStateStore(), PortfolioUpdated(event_type="portfolio", ts=ts, snapshot=portfolio))
    state = reduce_event(state, PositionUpdated(event_type="position", ts=ts, snapshot=position))
    snapshot = state.snapshot()
    assert snapshot.portfolio == portfolio
    assert len(snapshot.positions) == 1

