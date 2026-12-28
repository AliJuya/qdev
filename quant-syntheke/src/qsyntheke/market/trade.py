from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.instruments.exchange import ExchangeName
from qsyntheke.instruments.market_type import MarketType
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class Trade(ContractModel):
    schema_name: Literal["qsyntheke.market.trade"] = "qsyntheke.market.trade"
    schema_version: Literal["1.0.0"] = "1.0.0"

    trade_id: str
    symbol: Symbol
    exchange: ExchangeName
    market: MarketType
    event_time: UtcDateTime
    price: float
    quantity: float
    quote_quantity: float | None = None
    side: str | None = None

