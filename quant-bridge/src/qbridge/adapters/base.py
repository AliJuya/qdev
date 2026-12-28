from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import AsyncIterator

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


class BaseBrokerAdapter(ABC):
    def __init__(self, *, venue: str) -> None:
        self.venue = venue

    @abstractmethod
    async def connect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def disconnect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def submit_order(self, request: OrderRequest) -> SubmissionReceipt:
        raise NotImplementedError

    @abstractmethod
    async def cancel_order(self, intent: CancelIntent) -> SubmissionReceipt:
        raise NotImplementedError

    @abstractmethod
    async def replace_order(self, intent: ReplaceIntent) -> SubmissionReceipt:
        raise NotImplementedError

    @abstractmethod
    async def fetch_open_orders(self, account_id: str, symbol: str | None = None) -> list[OrderState]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_positions(self, account_id: str) -> list[PositionSnapshot]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_balances(self, account_id: str) -> list[BalanceSnapshot]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_account_state(self, account_id: str) -> AccountStateSnapshot:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    async def reconcile(self, account_id: str) -> ReconciliationReport:
        raise NotImplementedError

    @abstractmethod
    async def load_instruments(self) -> list[InstrumentDefinition]:
        raise NotImplementedError

    @abstractmethod
    async def capabilities(self) -> BrokerCapabilities:
        raise NotImplementedError

    @abstractmethod
    def stream_events(self) -> AsyncIterator[BridgeEvent]:
        raise NotImplementedError
