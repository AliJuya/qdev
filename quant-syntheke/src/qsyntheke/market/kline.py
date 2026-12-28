from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.instruments.exchange import ExchangeName
from qsyntheke.instruments.market_type import MarketType
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class Kline(ContractModel):
    schema_name: Literal["qsyntheke.market.kline"] = "qsyntheke.market.kline"
    schema_version: Literal["1.0.0"] = "1.0.0"

    symbol: Symbol
    exchange: ExchangeName
    market: MarketType
    interval: str
    open_time: UtcDateTime
    close_time: UtcDateTime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    quote_volume: float = 0.0
    trade_count: int = 0


