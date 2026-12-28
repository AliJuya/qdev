from __future__ import annotations

from enum import Enum


class ExchangeName(str, Enum):
    BINANCE = "binance"
    BYBIT = "bybit"
    OKX = "okx"
    HYPERLIQUID = "hyperliquid"
    CUSTOM = "custom"

