from __future__ import annotations

from typing import Protocol, runtime_checkable

from qsyntheke.account.portfolio import PortfolioSnapshot, PortfolioTarget
from qsyntheke.execution.fill import Fill
from qsyntheke.market.bar import Bar


@runtime_checkable
class Strategy(Protocol):
    strategy_id: str

    def on_start(self, portfolio: PortfolioSnapshot) -> tuple[PortfolioTarget, ...]: ...

    def on_bar(self, bar: Bar, portfolio: PortfolioSnapshot) -> tuple[PortfolioTarget, ...]: ...

    def on_fill(self, fill: Fill, portfolio: PortfolioSnapshot) -> tuple[PortfolioTarget, ...]: ...

    def on_stop(self, portfolio: PortfolioSnapshot) -> tuple[PortfolioTarget, ...]: ...

