from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from qbridge.core.errors import SerializationError
from qbridge.contracts.events import (
    BalanceUpdated,
    BrokerDisconnected,
    BrokerReconnected,
    BridgeEvent,
    OrderAccepted,
    OrderCanceled,
    OrderExpired,
    OrderFilled,
    OrderPartiallyFilled,
    OrderRejected,
    OrderReplaced,
    OrderSubmitted,
    PositionUpdated,
    ReconciliationCompleted,
)


class EventCodec:
    def __init__(self, event_types: Iterable[type[BridgeEvent]] | None = None) -> None:
        types = tuple(
            event_types
            or (
                OrderSubmitted,
                OrderAccepted,
                OrderRejected,
                OrderPartiallyFilled,
                OrderFilled,
                OrderCanceled,
                OrderExpired,
                OrderReplaced,
                PositionUpdated,
                BalanceUpdated,
                BrokerDisconnected,
                BrokerReconnected,
                ReconciliationCompleted,
            )
        )
        self._by_schema = {event_type.model_fields["schema_version"].default: event_type for event_type in types}

    def encode(self, event: BridgeEvent) -> dict[str, Any]:
        return event.model_dump(mode="json")

    def decode(self, payload: dict[str, Any]) -> BridgeEvent:
        schema_version = payload.get("schema_version")
        event_type = self._by_schema.get(schema_version)
        if event_type is None:
            raise SerializationError(f"unknown event schema_version: {schema_version!r}")
        return event_type.model_validate(payload)
