from __future__ import annotations

from enum import Enum


class MarketType(str, Enum):
    SPOT = "spot"
    USDM_FUTURES = "usdm_futures"
    COINM_FUTURES = "coinm_futures"
    PERP = "perp"
    CUSTOM = "custom"

