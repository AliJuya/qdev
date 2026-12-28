from collections.abc import AsyncIterator

from qbridge.adapters.base import BaseBrokerAdapter
from qbridge.adapters.protocol import BrokerAdapter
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


class FakeAdapter(BaseBrokerAdapter):
    async def connect(self) -> None:
        return None

    async def disconnect(self) -> None:
        return None

    async def submit_order(self, request: OrderRequest) -> SubmissionReceipt:
        return SubmissionReceipt(intent_id="QB-intent-1", accepted=True)

    async def cancel_order(self, intent: CancelIntent) -> SubmissionReceipt:
        return SubmissionReceipt(intent_id=intent.intent_id, accepted=True)

    async def replace_order(self, intent: ReplaceIntent) -> SubmissionReceipt:
        return SubmissionReceipt(intent_id=intent.intent_id, accepted=True)

    async def fetch_open_orders(self, account_id: str, symbol: str | None = None) -> list[OrderState]:
        return []

    async def fetch_positions(self, account_id: str) -> list[PositionSnapshot]:
        return []

    async def fetch_balances(self, account_id: str) -> list[BalanceSnapshot]:
        return []

    async def fetch_account_state(self, account_id: str) -> AccountStateSnapshot:
        return AccountStateSnapshot(
            account_id=account_id,
            venue=self.venue,
            total_initial_margin="0",
            total_maint_margin="0",
            total_wallet_balance="0",
            total_unrealized_profit="0",
            total_margin_balance="0",
            total_position_initial_margin="0",
            total_open_order_initial_margin="0",
            total_cross_wallet_balance="0",
            total_cross_unpnl="0",
            available_balance="0",
            max_withdraw_amount="0",
        )

    async def fetch_order_history(
        self,
        account_id: str,
        *,
        symbol: str,
        start_time=None,
        end_time=None,
        limit: int = 100,
        include_protection: bool = True,
    ) -> list[OrderHistoryEntry]:
        return []

    async def fetch_trade_history(
        self,
        account_id: str,
        *,
        symbol: str,
        start_time=None,
        end_time=None,
        limit: int = 100,
        from_id: int | None = None,
    ) -> list[TradeHistoryEntry]:
        return []

    async def fetch_income_history(
        self,
        account_id: str,
        *,
        symbol: str | None = None,
        income_type: str | None = None,
        start_time=None,
        end_time=None,
        limit: int = 100,
        page: int | None = None,
    ) -> list[IncomeRecord]:
        return []

    async def reconcile(self, account_id: str) -> ReconciliationReport:
        return ReconciliationReport(account_id=account_id, venue=self.venue, status="clean")

    async def load_instruments(self) -> list[InstrumentDefinition]:
        return []

    async def capabilities(self) -> BrokerCapabilities:
        return BrokerCapabilities(venue=self.venue)

    async def _stream(self) -> AsyncIterator[BridgeEvent]:
        if False:
            yield

    def stream_events(self) -> AsyncIterator[BridgeEvent]:
        return self._stream()


def test_base_adapter_shape_satisfies_protocol() -> None:
    adapter = FakeAdapter(venue="simulator")
    assert isinstance(adapter, BrokerAdapter)
