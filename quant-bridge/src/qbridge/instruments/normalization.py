from __future__ import annotations

from qbridge.contracts.instruments import InstrumentDefinition


def normalize_symbol(symbol: str) -> str:
    return symbol.strip().upper()


def instrument_key(instrument: InstrumentDefinition) -> tuple[str, str]:
    return (instrument.instrument.venue, instrument.instrument.symbol)
