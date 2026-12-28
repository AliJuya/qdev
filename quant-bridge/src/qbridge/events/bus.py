from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from qbridge.contracts.events import BridgeEvent


class AsyncEventBus:
    def __init__(self) -> None:
        self._subscribers: list[asyncio.Queue[BridgeEvent | None]] = []

    async def publish(self, event: BridgeEvent) -> None:
        for subscriber in list(self._subscribers):
            await subscriber.put(event)

    async def close(self) -> None:
        for subscriber in list(self._subscribers):
            await subscriber.put(None)

    async def subscribe(self) -> AsyncIterator[BridgeEvent]:
        queue: asyncio.Queue[BridgeEvent | None] = asyncio.Queue()
        self._subscribers.append(queue)
        try:
            while True:
                item = await queue.get()
                if item is None:
                    return
                yield item
        finally:
            self._subscribers.remove(queue)
