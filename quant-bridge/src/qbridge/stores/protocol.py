from __future__ import annotations

from typing import Any, Protocol

from pydantic import Field

from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class StoredEventRecord(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("stored_event_record", 1))
    event_id: NonEmptyText
    stored_at: UtcDateTime = Field(default_factory=utc_now)
    payload_schema_version: NonEmptyText
    payload: dict[str, Any]


class SnapshotRecord(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("snapshot_record", 1))
    snapshot_key: NonEmptyText
    stored_at: UtcDateTime = Field(default_factory=utc_now)
    payload: dict[str, Any]


class EventLogStore(Protocol):
    async def append(self, *, event_id: str, schema_version: str, payload: dict[str, Any]) -> StoredEventRecord:
        ...

    async def read(self) -> list[StoredEventRecord]:
        ...


class SnapshotStore(Protocol):
    async def put(self, key: str, payload: dict[str, Any]) -> SnapshotRecord:
        ...

    async def get(self, key: str) -> SnapshotRecord | None:
        ...
