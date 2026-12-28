from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from qsyntheke.core.base import ContractModel
from qsyntheke.instruments.exchange import ExchangeName
from qsyntheke.instruments.market_type import MarketType
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timeframe import TimeFrame
from qsyntheke.time.timestamp import UtcDateTime


class Bar(ContractModel):
    schema_name: Literal["qsyntheke.market.bar"] = "qsyntheke.market.bar"
    schema_version: Literal["1.0.0"] = "1.0.0"

    symbol: Symbol
    exchange: ExchangeName
    market: MarketType
    timeframe: TimeFrame
    open_time: UtcDateTime
    close_time: UtcDateTime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    quote_volume: float = 0.0
    trade_count: int = 0

    @model_validator(mode="after")
    def validate_price_bounds(self) -> "Bar":
        if self.close_time <= self.open_time:
            raise ValueError("bar close_time must be greater than open_time")
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("bar high must be at least max(open, close, low)")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("bar low must be at most min(open, close, high)")
        return self

