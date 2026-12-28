from __future__ import annotations

from typing import Protocol

from qbridge.contracts.events import BridgeEvent


class EventHandler(Protocol):
    async def __call__(self, event: BridgeEvent) -> None:
        ...
