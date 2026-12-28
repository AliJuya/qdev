from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import EventSource, PositionSide, RiskStatus
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class RiskDecision(ContractModel):
    schema_name: Literal["qsyntheke.risk.risk_decision"] = "qsyntheke.risk.risk_decision"
    schema_version: Literal["1.0.0"] = "1.0.0"

    decision_id: NonEmptyText
    target_id: NonEmptyText
    source: EventSource
    event_time: UtcDateTime
    symbol: Symbol
    position_side: PositionSide
    status: RiskStatus
    approved_target_id: NonEmptyText | None = None
    approved_quantity: float | None = None
    approved_notional_usd: float | None = None
    reason: NonEmptyText

