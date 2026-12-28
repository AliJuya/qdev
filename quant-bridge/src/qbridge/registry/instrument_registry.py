from __future__ import annotations

from qbridge.contracts.instruments import InstrumentDefinition


class InstrumentRegistry:
    def __init__(self) -> None:
        self._instruments: dict[tuple[str, str], InstrumentDefinition] = {}

    def put(self, definition: InstrumentDefinition) -> None:
        key = (definition.instrument.venue, definition.instrument.symbol)
        self._instruments[key] = definition

    def get(self, venue: str, symbol: str) -> InstrumentDefinition | None:
        return self._instruments.get((venue, symbol.upper()))
