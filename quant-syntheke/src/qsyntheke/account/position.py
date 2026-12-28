from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import PositionSide
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class PositionSnapshot(ContractModel):
    schema_name: Literal["qsyntheke.account.position_snapshot"] = "qsyntheke.account.position_snapshot"
    schema_version: Literal["1.0.0"] = "1.0.0"

    as_of_time: UtcDateTime
    symbol: Symbol
    position_side: PositionSide
    quantity: float
    avg_entry_price: float | None = None
    mark_price: float | None = None
    gross_notional_usd: float = 0.0
    realized_pnl_usd: float = 0.0
    unrealized_pnl_usd: float = 0.0

