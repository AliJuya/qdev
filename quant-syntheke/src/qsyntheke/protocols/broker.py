from __future__ import annotations

from typing import Protocol, runtime_checkable

from qsyntheke.account.balance import BalanceSnapshot
from qsyntheke.account.portfolio import PortfolioSnapshot
from qsyntheke.account.position import PositionSnapshot
from qsyntheke.execution.broker_capabilities import BrokerCapabilities
from qsyntheke.execution.fill import Fill
from qsyntheke.execution.order_intent import OrderIntent
from qsyntheke.execution.order_state import OrderState
from qsyntheke.execution.submission_receipt import SubmissionReceipt


@runtime_checkable
class Broker(Protocol):
    async def connect(self) -> None: ...

    async def disconnect(self) -> None: ...

    async def submit(self, intent: OrderIntent) -> SubmissionReceipt: ...

    async def cancel(self, order_id: str) -> SubmissionReceipt: ...

    async def balances(self) -> tuple[BalanceSnapshot, ...]: ...

    async def positions(self) -> tuple[PositionSnapshot, ...]: ...

    async def portfolio(self) -> PortfolioSnapshot: ...

    async def open_orders(self, symbol: str | None = None) -> tuple[OrderState, ...]: ...

    async def fills(self, symbol: str | None = None) -> tuple[Fill, ...]: ...

    async def capabilities(self) -> BrokerCapabilities: ...

