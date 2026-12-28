from __future__ import annotations

from typing import Protocol, runtime_checkable

from qsyntheke.account.portfolio import PortfolioSnapshot, PortfolioTarget
from qsyntheke.market.bar import Bar
from qsyntheke.risk.risk_result import RiskDecision


@runtime_checkable
class RiskModel(Protocol):
    def evaluate(self, target: PortfolioTarget, portfolio: PortfolioSnapshot, bar: Bar) -> RiskDecision: ...

