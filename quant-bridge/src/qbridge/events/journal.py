from __future__ import annotations

from qbridge.contracts.events import BridgeEvent
from qbridge.events.codec import EventCodec
from qbridge.stores.protocol import EventLogStore, StoredEventRecord


class EventJournal:
    def __init__(self, store: EventLogStore, codec: EventCodec | None = None) -> None:
        self.store = store
        self.codec = codec or EventCodec()

    async def append(self, event: BridgeEvent) -> StoredEventRecord:
        payload = self.codec.encode(event)
        return await self.store.append(event_id=event.event_id, schema_version=event.schema_version, payload=payload)

    async def read(self) -> list[BridgeEvent]:
        records = await self.store.read()
        return [self.codec.decode(record.payload) for record in records]
