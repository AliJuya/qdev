from __future__ import annotations

from collections.abc import Iterable, Iterator

from qbridge.contracts.events import BridgeEvent


def replay_events(events: Iterable[BridgeEvent]) -> Iterator[BridgeEvent]:
    for event in events:
        yield event
