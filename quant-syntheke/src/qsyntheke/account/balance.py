from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.time.timestamp import UtcDateTime


class BalanceSnapshot(ContractModel):
    schema_name: Literal["qsyntheke.account.balance_snapshot"] = "qsyntheke.account.balance_snapshot"
    schema_version: Literal["1.0.0"] = "1.0.0"

    as_of_time: UtcDateTime
    cash_usd: float
    equity_usd: float
    fees_paid_usd: float = 0.0
    buying_power_usd: float | None = None
    base_currency: NonEmptyText = "USD"

