from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.exchange import ExchangeName
from qsyntheke.instruments.market_type import MarketType
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timeframe import TimeFrame
from qsyntheke.time.timerange import TimeRange


class DataRequest(ContractModel):
    schema_name: Literal["qsyntheke.data.data_request"] = "qsyntheke.data.data_request"
    schema_version: Literal["1.0.0"] = "1.0.0"

    request_id: NonEmptyText
    dataset_name: NonEmptyText
    exchange: ExchangeName
    market: MarketType
    symbols: tuple[Symbol, ...] = ()
    time_range: TimeRange | None = None
    timeframe: TimeFrame | None = None
    columns: tuple[NonEmptyText, ...] = ()
    universe_name: NonEmptyText | None = None
    limit: int | None = None

