from __future__ import annotations

from decimal import Decimal

from qbridge.core.invariants import parse_exact_decimal


def as_decimal(value: Decimal | int | str) -> Decimal:
    return parse_exact_decimal(value)


def normalize_decimal_string(value: Decimal | int | str) -> str:
    return format(as_decimal(value), "f")


def is_multiple_of_step(value: Decimal | int | str, step: Decimal | int | str) -> bool:
    amount = as_decimal(value)
    step_size = as_decimal(step)
    if step_size <= Decimal("0"):
        raise ValueError("step must be positive")
    return (amount / step_size).to_integral_value() * step_size == amount


def quantize_to_step(value: Decimal | int | str, step: Decimal | int | str) -> Decimal:
    amount = as_decimal(value)
    step_size = as_decimal(step)
    if step_size <= Decimal("0"):
        raise ValueError("step must be positive")
    steps = (amount / step_size).to_integral_value(rounding="ROUND_DOWN")
    return steps * step_size
