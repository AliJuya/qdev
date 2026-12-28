from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime
from threading import Lock

from pydantic import Field

from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


def _slug_component(value: str) -> str:
    candidate = re.sub(r"[^A-Za-z0-9]+", "-", value.strip()).strip("-").lower()
    if not candidate:
        raise ValueError("identifier component must contain at least one alphanumeric character")
    return candidate


def _symbol_component(value: str) -> str:
    candidate = re.sub(r"[^A-Za-z0-9]+", "", value.strip()).upper()
    if not candidate:
        raise ValueError("symbol component must contain at least one alphanumeric character")
    return candidate


def assert_safe_identifier(value: str) -> str:
    if not SAFE_ID_RE.fullmatch(value):
        raise ValueError(f"unsafe identifier: {value!r}")
    return value


def new_prefixed_id(prefix: str, timestamp: datetime | None = None) -> str:
    moment = (timestamp or utc_now()).strftime("%Y%m%dT%H%M%S%fZ")
    return assert_safe_identifier(f"QB-{_slug_component(prefix)}-{moment}")


class ClientOrderIdParts(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("client_order_id_parts", 1))
    system: NonEmptyText
    strategy_id: NonEmptyText
    venue: NonEmptyText
    symbol: NonEmptyText
    created_at: UtcDateTime = Field(default_factory=utc_now)
    sequence: int

    def build(self) -> str:
        timestamp = self.created_at.strftime("%Y%m%dT%H%M%S%fZ")
        return assert_safe_identifier(
            "QB-"
            f"{_slug_component(self.system)}-"
            f"{_slug_component(self.strategy_id)}-"
            f"{_slug_component(self.venue)}-"
            f"{_symbol_component(self.symbol)}-"
            f"{timestamp}-"
            f"{self.sequence:06d}"
        )


class ClientOrderIdFactory:
    def __init__(self, system: str = "quantbridge") -> None:
        self.system = _slug_component(system)
        self._lock = Lock()
        self._sequences: defaultdict[tuple[str, str, str], int] = defaultdict(int)

    def next_id(self, *, strategy_id: str, venue: str, symbol: str, created_at: datetime | None = None) -> str:
        key = (_slug_component(strategy_id), _slug_component(venue), _slug_component(symbol))
        with self._lock:
            self._sequences[key] += 1
            sequence = self._sequences[key]
        parts = ClientOrderIdParts(
            system=self.system,
            strategy_id=strategy_id,
            venue=venue,
            symbol=symbol,
            created_at=created_at or utc_now(),
            sequence=sequence,
        )
        return parts.build()
