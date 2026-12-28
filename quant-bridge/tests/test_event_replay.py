import asyncio
from decimal import Decimal

from qbridge.contracts.events import OrderFilled
from qbridge.contracts.fills import Fill
from qbridge.contracts.orders import OrderReference, OrderState
from qbridge.core.enums import LiquidityIndicator, OrderStatus, OrderType, Side
from qbridge.events.codec import EventCodec
from qbridge.events.journal import EventJournal
from qbridge.stores.memory import InMemoryEventLogStore


def _filled_event() -> OrderFilled:
    reference = OrderReference(venue="binance_usdm", symbol="ETHUSDT", client_order_id="QB-order-1")
    state = OrderState(
        reference=reference,
        account_id="main",
        side=Side.BUY,
        order_type=OrderType.MARKET,
        status=OrderStatus.FILLED,
        quantity="0.5",
        executed_quantity="0.5",
        remaining_quantity="0",
        avg_price="3500",
    )
    fill = Fill(
        order_id=reference.order_id,
        client_order_id=reference.client_order_id,
        venue="binance_usdm",
        symbol="ETHUSDT",
        side=Side.BUY,
        quantity="0.5",
        price="3500",
        fee_amount="0.25",
        fee_asset="USDT",
        liquidity=LiquidityIndicator.TAKER,
    )
    return OrderFilled(venue="binance_usdm", account_id="main", order_id=reference.order_id, order=state, fill=fill)


def test_event_codec_round_trip_preserves_type() -> None:
    event = _filled_event()
    codec = EventCodec()
    payload = codec.encode(event)
    decoded = codec.decode(payload)

    assert isinstance(decoded, OrderFilled)
    assert decoded.fill.price == Decimal("3500")


def test_event_journal_round_trip() -> None:
    async def _exercise() -> list[object]:
        event = _filled_event()
        journal = EventJournal(InMemoryEventLogStore())
        await journal.append(event)
        return await journal.read()

    restored = asyncio.run(_exercise())

    assert len(restored) == 1
    assert isinstance(restored[0], OrderFilled)
