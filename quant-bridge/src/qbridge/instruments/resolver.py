from __future__ import annotations

from qbridge.contracts.instruments import InstrumentDefinition
from qbridge.instruments.symbol_map import SymbolMap
from qbridge.registry.instrument_registry import InstrumentRegistry


class InstrumentResolver:
    def __init__(self, registry: InstrumentRegistry, symbol_map: SymbolMap | None = None) -> None:
        self.registry = registry
        self.symbol_map = symbol_map or SymbolMap()

    def resolve(self, venue: str, symbol: str) -> InstrumentDefinition | None:
        canonical_symbol = self.symbol_map.resolve(venue=venue, symbol=symbol)
        return self.registry.get(venue, canonical_symbol)
