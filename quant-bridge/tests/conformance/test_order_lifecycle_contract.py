from qbridge.contracts.orders import OrderReference, OrderState
from qbridge.core.enums import OrderStatus, OrderType, Side


def test_order_state_contract_can_represent_zero_remaining_quantity() -> None:
    state = OrderState(
        reference=OrderReference(venue="simulator", symbol="BTCUSDT"),
        account_id="paper_main",
        side=Side.BUY,
        order_type=OrderType.MARKET,
        status=OrderStatus.FILLED,
        quantity="1",
        executed_quantity="1",
        remaining_quantity="0",
        avg_price="100000",
    )

    assert state.remaining_quantity == 0
