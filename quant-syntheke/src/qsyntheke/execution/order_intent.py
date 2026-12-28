from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import EventSource, OrderType, PositionSide, Side
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class OrderIntent(ContractModel):
    schema_name: Literal["qsyntheke.execution.order_intent"] = "qsyntheke.execution.order_intent"
    schema_version: Literal["1.0.0"] = "1.0.0"

    order_intent_id: NonEmptyText
    strategy_id: NonEmptyText
    source: EventSource
    event_time: UtcDateTime
    symbol: Symbol
    side: Side
    position_side: PositionSide
    order_type: OrderType
    quantity: float | None = None
    notional_usd: float | None = None
    limit_price: float | None = None
    reduce_only: bool = False
    time_in_force: NonEmptyText | None = None
    parent_signal_id: NonEmptyText | None = None

    @model_validator(mode="after")
    def validate_sizing(self) -> "OrderIntent":
        if self.quantity is None and self.notional_usd is None:
            raise ValueError("order intent requires quantity or notional_usd")
        return self

