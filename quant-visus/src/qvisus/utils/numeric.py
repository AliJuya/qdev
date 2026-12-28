from __future__ import annotations

from decimal import Decimal
from typing import Any


def to_decimal(value: Any, default: Decimal | None = None) -> Decimal | None:
    if value is None:
        return default
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise TypeError("boolean is not a numeric contract value")
    if isinstance(value, (int, str)):
        return Decimal(str(value))
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        if "amount" in value:
            return to_decimal(value["amount"], default=default)
        if "value" in value:
            return to_decimal(value["value"], default=default)
    return Decimal(str(value))

