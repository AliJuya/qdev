from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from qvisus.contracts.events import FillRecorded, OrderUpdated
from qvisus.contracts.fills import FillSnapshot
from qvisus.contracts.orders import OrderSnapshot
from qvisus.state.live_state import VisualStateStore
from qvisus.state.reducer import LiveStateReducer


def test_live_reducer_upserts_orders_and_appends_fills() -> None:
    ts = datetime(2026, 1, 1, tzinfo=UTC)
    order = OrderSnapshot(
        ts=ts,
        profile_id="p",
        account_id="a",
        venue="sim",
        symbol="BTCUSDT",
        order_id="ORD-1",
        client_order_id="CID-1",
        side="BUY",
        order_type="LIMIT",
        status="OPEN",
        quantity=Decimal("1"),
        filled_quantity=Decimal("0"),
        remaining_quantity=Decimal("1"),
        price=Decimal("100"),
        stop_price=None,
        avg_fill_price=None,
        reduce_only=False,
        post_only=False,
        time_in_force="GTC",
        strategy_id=None,
        signal_id=None,
    )
    fill = FillSnapshot(
        ts=ts,
        profile_id="p",
        account_id="a",
        venue="sim",
        symbol="BTCUSDT",
        fill_id="F-1",
        order_id="ORD-1",
        client_order_id="CID-1",
        side="BUY",
        quantity=Decimal("1"),
        price=Decimal("100"),
        fee=Decimal("1"),
        fee_asset="USD",
        strategy_id=None,
        signal_id=None,
    )
    reducer = LiveStateReducer()
    state = reducer.apply(VisualStateStore(), OrderUpdated(event_type="order", ts=ts, snapshot=order))
    state = reducer.apply(state, FillRecorded(event_type="fill", ts=ts, snapshot=fill))
    assert len(state.orders) == 1
    assert len(state.fills) == 1

