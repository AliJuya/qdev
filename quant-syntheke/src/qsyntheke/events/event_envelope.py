from __future__ import annotations

from typing import Any

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import EventSource
from qsyntheke.core.invariants import NonEmptyText, UtcDateTime
from qsyntheke.events.event_type import EventType


class EventEnvelope(ContractModel):
    schema_name: str = "event_envelope"
    event_id: NonEmptyText
    event_type: EventType
    source: EventSource
    event_time: UtcDateTime
    sequence: int = Field(ge=0)
    subject: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, str] = Field(default_factory=dict)

