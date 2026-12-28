from __future__ import annotations

from decimal import Decimal


def format_decimal(value: Decimal | None, places: int = 2) -> str:
    if value is None:
        return "-"
    return f"{value:.{places}f}"


def mask_account_id(value: str) -> str:
    if len(value) <= 4:
        return value
    return f"{value[:2]}***{value[-2:]}"

