from __future__ import annotations

from datetime import datetime
from typing import AsyncIterator, Protocol, runtime_checkable

from qbridge.contracts.account_state import AccountStateSnapshot
from qbridge.contracts.balances import BalanceSnapshot
from qbridge.contracts.capabilities import BrokerCapabilities
from qbridge.contracts.events import BridgeEvent
from qbridge.contracts.income import IncomeRecord
from qbridge.contracts.intents import CancelIntent, ReplaceIntent
from qbridge.contracts.instruments import InstrumentDefinition
from qbridge.contracts.order_history import OrderHistoryEntry
from qbridge.contracts.orders import OrderRequest, OrderState, SubmissionReceipt
from qbridge.contracts.positions import PositionSnapshot
from qbridge.contracts.reconciliation import ReconciliationReport
from qbridge.contracts.trade_history import TradeHistoryEntry


@runtime_checkable
class BrokerAdapter(Protocol):
    venue: str

    async def connect(self) -> None:
        ...

    async def disconnect(self) -> None:
        ...

    async def submit_order(self, request: OrderRequest) -> SubmissionReceipt:
        ...

    async def cancel_order(self, intent: CancelIntent) -> SubmissionReceipt:
        ...

    async def replace_order(self, intent: ReplaceIntent) -> SubmissionReceipt:
        ...

    async def fetch_open_orders(self, account_id: str, symbol: str | None = None) -> list[OrderState]:
        ...

    async def fetch_positions(self, account_id: str) -> list[PositionSnapshot]:
        ...

    async def fetch_balances(self, account_id: str) -> list[BalanceSnapshot]:
        ...

    async def fetch_account_state(self, account_id: str) -> AccountStateSnapshot:
        ...

    async def fetch_order_history(
        self,
        account_id: str,
        *,
        symbol: str,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        include_protection: bool = True,
    ) -> list[OrderHistoryEntry]:
        ...

    async def fetch_trade_history(
        self,
        account_id: str,
        *,
        symbol: str,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        from_id: int | None = None,
    ) -> list[TradeHistoryEntry]:
        ...

    async def fetch_income_history(
        self,
        account_id: str,
        *,
        symbol: str | None = None,
        income_type: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        page: int | None = None,
    ) -> list[IncomeRecord]:
        ...

    async def reconcile(self, account_id: str) -> ReconciliationReport:
        ...

    async def load_instruments(self) -> list[InstrumentDefinition]:
        ...

    async def capabilities(self) -> BrokerCapabilities:
        ...

    def stream_events(self) -> AsyncIterator[BridgeEvent]:
        ...
