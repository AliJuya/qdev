from decimal import Decimal

import pytest
from pydantic import ValidationError

from qbridge.contracts.intents import OrderIntent
from qbridge.core.decimal import is_multiple_of_step, quantize_to_step
from qbridge.core.enums import OrderType, Side


def test_float_inputs_are_rejected_for_execution_contracts() -> None:
    with pytest.raises(ValidationError):
        OrderIntent(
            account_id="main",
            venue="binance_usdm",
            symbol="BTCUSDT",
            side=Side.BUY,
            order_type=OrderType.MARKET,
            quantity=0.5,
        )


def test_quantize_to_step_rounds_down() -> None:
    assert quantize_to_step("1.239", "0.01") == Decimal("1.23")


def test_step_multiple_detection_is_exact() -> None:
    assert is_multiple_of_step("1.20", "0.01") is True
    assert is_multiple_of_step("1.205", "0.01") is False
