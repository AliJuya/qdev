from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import EventSource, FillLiquidity, PositionSide, Side
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class Fill(ContractModel):
    schema_name: Literal["qsyntheke.execution.fill"] = "qsyntheke.execution.fill"
    schema_version: Literal["1.0.0"] = "1.0.0"

    fill_id: NonEmptyText
    order_id: NonEmptyText
    source: EventSource
    event_time: UtcDateTime
    symbol: Symbol
    side: Side
    position_side: PositionSide
    fill_price: float
    fill_quantity: float
    fill_notional_usd: float | None = None
    fee_paid: float = 0.0
    fee_asset: str | None = None
    liquidity: FillLiquidity = FillLiquidity.UNKNOWN

