from __future__ import annotations

from typing import Literal

from qsyntheke.account.balance import BalanceSnapshot
from qsyntheke.account.position import PositionSnapshot
from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import EventSource, PositionSide
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.instruments.symbol import Symbol
from qsyntheke.time.timestamp import UtcDateTime


class PortfolioSnapshot(ContractModel):
    schema_name: Literal["qsyntheke.account.portfolio_snapshot"] = "qsyntheke.account.portfolio_snapshot"
    schema_version: Literal["1.0.0"] = "1.0.0"

    as_of_time: UtcDateTime
    positions: tuple[PositionSnapshot, ...] = ()
    balance: BalanceSnapshot
    realized_pnl_usd: float = 0.0
    unrealized_pnl_usd: float = 0.0
    net_pnl_usd: float = 0.0
    gross_exposure_usd: float = 0.0
    net_exposure_usd: float = 0.0


class PortfolioTarget(ContractModel):
    schema_name: Literal["qsyntheke.account.portfolio_target"] = "qsyntheke.account.portfolio_target"
    schema_version: Literal["1.0.0"] = "1.0.0"

    target_id: NonEmptyText
    strategy_id: NonEmptyText | None = None
    source: EventSource
    event_time: UtcDateTime
    symbol: Symbol
    position_side: PositionSide
    target_quantity: float
    target_notional_usd: float | None = None
    target_price: float | None = None
    exit_policy_id: NonEmptyText | None = None
    parent_signal_id: NonEmptyText | None = None
    reason: str | None = None

