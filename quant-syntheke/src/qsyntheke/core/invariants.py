from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from pydantic import BeforeValidator


def ensure_utc_datetime(value: Any) -> datetime:
    if isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
    elif isinstance(value, datetime):
        dt = value
    else:
        raise TypeError(f"Expected datetime-compatible value, got {type(value)!r}")
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def normalize_non_empty_text(value: Any) -> str:
    text = str(value).strip()
    if not text:
        raise ValueError("text field must not be empty")
    return text


def normalize_symbol_text(value: Any) -> str:
    text = str(value).strip().upper()
    if not text:
        raise ValueError("symbol must not be empty")
    return text


UtcDateTime = Annotated[datetime, BeforeValidator(ensure_utc_datetime)]
NonEmptyText = Annotated[str, BeforeValidator(normalize_non_empty_text)]

