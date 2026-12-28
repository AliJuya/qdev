from __future__ import annotations

from datetime import datetime, timezone

from qbridge.core.invariants import parse_utc_datetime


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_utc(value: datetime | str) -> datetime:
    return parse_utc_datetime(value)


def to_unix_ms(value: datetime | str) -> int:
    timestamp = to_utc(value)
    return int(timestamp.timestamp() * 1000)


def from_unix_ms(value: int) -> datetime:
    return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
