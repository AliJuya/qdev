from __future__ import annotations

from typing import Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.exchange import ExchangeName
from qsyntheke.instruments.market_type import MarketType
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class UniverseMembership(ContractModel):
    schema_name: Literal["qsyntheke.market.universe_membership"] = "qsyntheke.market.universe_membership"
    schema_version: Literal["1.0.0"] = "1.0.0"

    universe_name: NonEmptyText
    symbol: Symbol
    as_of_time: UtcDateTime
    is_active: bool
    reason: str | None = None


class SymbolMetadataSnapshot(ContractModel):
    schema_name: Literal["qsyntheke.market.symbol_metadata_snapshot"] = (
        "qsyntheke.market.symbol_metadata_snapshot"
    )
    schema_version: Literal["1.0.0"] = "1.0.0"

    symbol: Symbol
    exchange: ExchangeName
    market: MarketType
    as_of_time: UtcDateTime
    exchange_status: NonEmptyText
    underlying_type: NonEmptyText | None = None
    base_asset: NonEmptyText | None = None
    quote_asset: NonEmptyText | None = None
    onboard_time: UtcDateTime | None = None
    extra_metadata: dict[str, str] = Field(default_factory=dict)


