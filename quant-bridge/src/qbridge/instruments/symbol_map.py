from __future__ import annotations


class SymbolMap:
    def __init__(self) -> None:
        self._aliases: dict[tuple[str, str], str] = {}

    def register_alias(self, *, venue: str, alias: str, canonical_symbol: str) -> None:
        self._aliases[(venue, alias.upper())] = canonical_symbol.upper()

    def resolve(self, *, venue: str, symbol: str) -> str:
        return self._aliases.get((venue, symbol.upper()), symbol.upper())
