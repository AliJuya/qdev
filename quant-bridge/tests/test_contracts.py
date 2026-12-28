from decimal import Decimal

import pytest

from qbridge.contracts.intents import BracketIntent, OrderIntent
from qbridge.contracts.orders import SubmissionReceipt
from qbridge.contracts.protection import ProtectionGroup, StopLossLeg, TakeProfitLeg
from qbridge.core.enums import OrderType, Side, TimeInForce


def test_order_intent_requires_price_for_limit_orders() -> None:
    with pytest.raises(Exception):
        OrderIntent(
            account_id="main",
            venue="binance_usdm",
            symbol="ETHUSDT",
            side=Side.BUY,
            order_type=OrderType.LIMIT,
            quantity="0.5",
        )


def test_bracket_intent_carries_normalized_protection() -> None:
    entry = OrderIntent(
        account_id="main",
        venue="binance_usdm",
        symbol="ETHUSDT",
        side=Side.BUY,
        order_type=OrderType.MARKET,
        quantity="0.5",
        strategy_id="rally_alpha_v1",
        signal_id="sig_123",
    )
    bracket = BracketIntent(
        account_id="main",
        venue="binance_usdm",
        strategy_id="rally_alpha_v1",
        signal_id="sig_123",
        entry=entry,
        protection=ProtectionGroup(
            stop_loss=StopLossLeg(trigger_price="3350.00"),
            take_profit=TakeProfitLeg(trigger_price="3650.00"),
        ),
    )

    assert bracket.entry.symbol == "ETHUSDT"
    assert bracket.protection.stop_loss is not None
    assert bracket.protection.stop_loss.trigger_price == Decimal("3350.00")
    assert bracket.protection.take_profit is not None


def test_submission_receipt_can_exist_without_immediate_primary_order() -> None:
    intent = OrderIntent(
        account_id="main",
        venue="binance_usdm",
        symbol="ETHUSDT",
        side=Side.SELL,
        order_type=OrderType.LIMIT,
        quantity="1",
        price="3600",
        time_in_force=TimeInForce.GTC,
    )
    receipt = SubmissionReceipt(intent_id=intent.intent_id, plan_id="QB-plan-1", accepted=True, message="queued")

    assert receipt.accepted is True
    assert receipt.primary_order is None
