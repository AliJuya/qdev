from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class SnapshotSource(Protocol):
    def snapshot(self):
        """Return a current immutable snapshot payload."""


@runtime_checkable
class EventSource(Protocol):
    def events(self):
        """Yield normalized events."""

