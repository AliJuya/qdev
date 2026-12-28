from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class RiskLimitSnapshot(ContractModel):
    schema_name: Literal["qsyntheke.risk.risk_limit_snapshot"] = "qsyntheke.risk.risk_limit_snapshot"
    schema_version: Literal["1.0.0"] = "1.0.0"

    as_of_time: UtcDateTime
    source_system: NonEmptyText
    symbol: Symbol | None = None
    shorting_allowed: bool = True
    max_abs_position_quantity: float | None = None
    max_abs_notional_usd: float | None = None
    max_gross_exposure_usd: float | None = None
    max_net_exposure_usd: float | None = None
    max_concentration_pct: float | None = None

