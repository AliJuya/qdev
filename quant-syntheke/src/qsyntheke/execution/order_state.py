from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import OrderStatus, OrderType, PositionSide, Side
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class OrderState(ContractModel):
    schema_name: Literal["qsyntheke.execution.order_state"] = "qsyntheke.execution.order_state"
    schema_version: Literal["1.0.0"] = "1.0.0"

    order_id: NonEmptyText
    venue: NonEmptyText
    symbol: Symbol
    side: Side
    position_side: PositionSide
    order_type: OrderType
    status: OrderStatus
    quantity: float
    executed_quantity: float = 0.0
    remaining_quantity: float | None = None
    avg_fill_price: float | None = None
    limit_price: float | None = None
    stop_price: float | None = None
    reduce_only: bool = False
    time_in_force: NonEmptyText | None = None
    created_at: UtcDateTime
    updated_at: UtcDateTime

