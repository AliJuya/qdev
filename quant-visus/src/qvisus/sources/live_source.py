from __future__ import annotations

from typing import Protocol


class LiveSource(Protocol):
    async def initial_snapshot(self):
        """Return the first normalized live snapshot."""

    def events(self):
        """Yield normalized live events."""

