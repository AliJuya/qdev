from __future__ import annotations

from qbridge.stores.protocol import SnapshotRecord, StoredEventRecord


class InMemoryEventLogStore:
    def __init__(self) -> None:
        self._records: list[StoredEventRecord] = []

    async def append(self, *, event_id: str, schema_version: str, payload: dict[str, object]) -> StoredEventRecord:
        record = StoredEventRecord(event_id=event_id, payload_schema_version=schema_version, payload=payload)
        self._records.append(record)
        return record

    async def read(self) -> list[StoredEventRecord]:
        return list(self._records)


class InMemorySnapshotStore:
    def __init__(self) -> None:
        self._snapshots: dict[str, SnapshotRecord] = {}

    async def put(self, key: str, payload: dict[str, object]) -> SnapshotRecord:
        record = SnapshotRecord(snapshot_key=key, payload=payload)
        self._snapshots[key] = record
        return record

    async def get(self, key: str) -> SnapshotRecord | None:
        return self._snapshots.get(key)
