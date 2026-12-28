from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator


def require_non_empty_text(value: str) -> str:
    text = value.strip()
    if not text:
        raise ValueError("value must not be blank")
    return text


def normalize_symbol(value: str) -> str:
    text = require_non_empty_text(value)
    return text.upper()


def parse_exact_decimal(value: Any) -> Decimal:
    if isinstance(value, float):
        raise ValueError("float inputs are not allowed in execution contracts")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("decimal string must not be blank")
        try:
            return Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"invalid decimal value: {value!r}") from exc
    raise TypeError(f"unsupported decimal input: {type(value)!r}")


def require_non_negative_decimal(value: Decimal) -> Decimal:
    if value < Decimal("0"):
        raise ValueError("value must be non-negative")
    return value


def require_positive_decimal(value: Decimal) -> Decimal:
    if value <= Decimal("0"):
        raise ValueError("value must be positive")
    return value


def parse_utc_datetime(value: Any) -> datetime:
    if isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        value = datetime.fromisoformat(text)
    if not isinstance(value, datetime):
        raise TypeError(f"unsupported datetime input: {type(value)!r}")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime values must be timezone-aware")
    return value.astimezone(timezone.utc)


ExactDecimal = Annotated[Decimal, BeforeValidator(parse_exact_decimal)]
NonEmptyText = Annotated[str, AfterValidator(require_non_empty_text)]
NonNegativeDecimal = Annotated[
    Decimal,
    BeforeValidator(parse_exact_decimal),
    AfterValidator(require_non_negative_decimal),
]
PositiveDecimal = Annotated[
    Decimal,
    BeforeValidator(parse_exact_decimal),
    AfterValidator(require_positive_decimal),
]
UtcDateTime = Annotated[datetime, BeforeValidator(parse_utc_datetime)]
UpperSymbol = Annotated[str, AfterValidator(normalize_symbol)]
