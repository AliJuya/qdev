import asyncio
from collections.abc import AsyncIterator
from decimal import Decimal

from qbridge.api import QuantBridge
from qbridge.adapters.base import BaseBrokerAdapter
from qbridge.contracts.account_state import AccountAssetSnapshot, AccountPositionSnapshot, AccountStateSnapshot
from qbridge.contracts.balances import BalanceSnapshot
from qbridge.contracts.capabilities import BrokerCapabilities
from qbridge.contracts.events import BridgeEvent
from qbridge.contracts.income import IncomeRecord
from qbridge.contracts.intents import CancelIntent, ReplaceIntent, UpdateProtectionIntent
from qbridge.contracts.instruments import InstrumentConstraints, InstrumentDefinition, InstrumentRef, LotSizeFilter, MinNotionalFilter, PriceFilter
from qbridge.contracts.order_history import OrderHistoryEntry
from qbridge.contracts.orders import OrderAck, OrderReference, OrderRequest, OrderState, SubmissionReceipt
from qbridge.contracts.positions import PositionSnapshot
from qbridge.contracts.protection import ProtectionGroup, StopLossLeg, TakeProfitLeg
from qbridge.contracts.reconciliation import ReconciliationReport
from qbridge.contracts.trade_history import TradeHistoryEntry
from qbridge.core.enums import AccountMode, LiquidityIndicator, MarginMode, OrderStatus, OrderTransport, OrderType, PositionSide, ReconciliationStatus, Side, TimeInForce


class RecordingAdapter(BaseBrokerAdapter):
    def __init__(self) -> None:
        super().__init__(venue="binance_usdm")
        self.submitted: list[OrderRequest] = []
        self.canceled_algo_ids: list[str] = []
        self.canceled_order_ids: list[str] = []
        self._open_orders: list[OrderState] = []
        self._open_algo_orders: list[OrderState] = []
        self._positions: list[PositionSnapshot] = [
            PositionSnapshot(
                account_id="main",
                venue="binance_usdm",
                symbol="ETHUSDT",
                position_side=PositionSide.LONG,
                quantity="0.010",
                entry_price="2100",
                margin_mode=MarginMode.CROSS,
            )
        ]
        self._account_state = AccountStateSnapshot(
            account_id="main",
            venue="binance_usdm",
            account_mode=AccountMode.HEDGE,
            total_initial_margin="1.0",
            total_maint_margin="0.5",
            total_wallet_balance="10.0",
            total_unrealized_profit="0.25",
            total_margin_balance="10.25",
            total_position_initial_margin="0.4",
            total_open_order_initial_margin="0.1",
            total_cross_wallet_balance="10.0",
            total_cross_unpnl="0.25",
            available_balance="9.75",
            max_withdraw_amount="9.75",
            assets=(
                AccountAssetSnapshot(
                    account_id="main",
                    venue="binance_usdm",
                    asset="USDT",
                    wallet_balance="10.0",
                    unrealized_profit="0.25",
                    margin_balance="10.25",
                    maint_margin="0.5",
                    initial_margin="1.0",
                    position_initial_margin="0.4",
                    open_order_initial_margin="0.1",
                    cross_wallet_balance="10.0",
                    cross_unpnl="0.25",
                    available_balance="9.75",
                    max_withdraw_amount="9.75",
                ),
            ),
            positions=(
                AccountPositionSnapshot(
                    account_id="main",
                    venue="binance_usdm",
                    symbol="ETHUSDT",
                    position_side=PositionSide.LONG,
                    quantity="0.010",
                    mark_price="2105",
                    unrealized_pnl="0.25",
                    margin_mode=MarginMode.CROSS,
                    notional="21.05",
                    initial_margin="0.4",
                    maint_margin="0.1",
                ),
            ),
        )
        self._order_history = [
            OrderHistoryEntry(
                reference=OrderReference(
                    venue="binance_usdm",
                    symbol="ETHUSDT",
                    client_order_id="QBORDER1",
                    venue_order_id="1001",
                ),
                account_id="main",
                side=Side.BUY,
                order_type=OrderType.LIMIT,
                position_side=PositionSide.LONG,
                status=OrderStatus.CANCELED,
                quantity="0.010",
                price="2000",
                transport=OrderTransport.STANDARD,
            ),
            OrderHistoryEntry(
                reference=OrderReference(
                    venue="binance_usdm",
                    symbol="ETHUSDT",
                    client_order_id="QBTP1",
                    venue_order_id="2001",
                ),
                account_id="main",
                side=Side.SELL,
                order_type=OrderType.TAKE_PROFIT_MARKET,
                position_side=PositionSide.LONG,
                status=OrderStatus.ACCEPTED,
                quantity="0.010",
                stop_price="2300",
                transport=OrderTransport.CONDITIONAL,
            ),
        ]
        self._trade_history = [
            TradeHistoryEntry(
                account_id="main",
                venue="binance_usdm",
                symbol="ETHUSDT",
                trade_id="3001",
                order_id="1001",
                side=Side.BUY,
                position_side=PositionSide.LONG,
                quantity="0.010",
                price="2000",
                quote_quantity="20.0",
                realized_pnl="0.5",
                fee_amount="-0.02",
                fee_asset="USDT",
                liquidity=LiquidityIndicator.TAKER,
            )
        ]
        self._income_history = [
            IncomeRecord(
                account_id="main",
                venue="binance_usdm",
                asset="USDT",
                income_type="REALIZED_PNL",
                income="0.50",
                symbol="ETHUSDT",
                info="REALIZED_PNL",
                transaction_id="9001",
                trade_id="3001",
            )
        ]

    async def connect(self) -> None:
        return None

    async def disconnect(self) -> None:
        return None

    async def submit_order(self, request: OrderRequest) -> SubmissionReceipt:
        self.submitted.append(request)
        reference = OrderReference(order_id=request.client_order_id or "QB-fake", venue=request.venue, symbol=request.symbol, client_order_id=request.client_order_id)
        return SubmissionReceipt(
            intent_id=request.client_order_id or "QB-intent",
            accepted=True,
            primary_order=OrderAck(reference=reference),
        )

    async def cancel_order(self, intent: CancelIntent) -> SubmissionReceipt:
        if intent.client_order_id is not None:
            self.canceled_order_ids.append(intent.client_order_id)
        return SubmissionReceipt(intent_id=intent.intent_id, accepted=True)

    async def replace_order(self, intent: ReplaceIntent) -> SubmissionReceipt:
        return SubmissionReceipt(intent_id=intent.intent_id, accepted=True)

    async def fetch_open_orders(self, account_id: str, symbol: str | None = None) -> list[OrderState]:
        return list(self._open_orders)

    async def fetch_positions(self, account_id: str) -> list[PositionSnapshot]:
        return list(self._positions)

    async def fetch_balances(self, account_id: str) -> list[BalanceSnapshot]:
        return []

    async def fetch_account_state(self, account_id: str) -> AccountStateSnapshot:
        return self._account_state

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
        if include_protection:
            records = [item for item in self._order_history if item.reference.symbol == symbol]
            return records[:limit]
        records = [
            item
            for item in self._order_history
            if item.reference.symbol == symbol and item.transport == OrderTransport.STANDARD
        ]
        return records[:limit]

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
        return [item for item in self._trade_history if item.symbol == symbol]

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
        records = list(self._income_history)
        if symbol is not None:
            records = [item for item in records if item.symbol == symbol]
        if income_type is not None:
            records = [item for item in records if item.income_type == income_type]
        return records

    async def reconcile(self, account_id: str) -> ReconciliationReport:
        return ReconciliationReport(account_id=account_id, venue=self.venue, status=ReconciliationStatus.CLEAN)

    async def load_instruments(self) -> list[InstrumentDefinition]:
        return [
            InstrumentDefinition(
                instrument=InstrumentRef(venue=self.venue, symbol="ETHUSDT"),
                status="TRADING",
                base_asset="ETH",
                quote_asset="USDT",
                constraints=InstrumentConstraints(
                    price_filter=PriceFilter(min_price="0.01", max_price="1000000", tick_size="0.01"),
                    lot_size_filter=LotSizeFilter(min_qty="0.001", max_qty="1000", step_size="0.001"),
                    market_lot_size_filter=LotSizeFilter(min_qty="0.001", max_qty="1000", step_size="0.001"),
                    min_notional_filter=MinNotionalFilter(notional="20"),
                ),
            )
        ]

    async def capabilities(self) -> BrokerCapabilities:
        return BrokerCapabilities(venue=self.venue)

    async def _stream(self) -> AsyncIterator[BridgeEvent]:
        if False:
            yield

    def stream_events(self) -> AsyncIterator[BridgeEvent]:
        return self._stream()

    async def is_hedge_mode(self) -> bool:
        return True

    async def fetch_open_algo_orders(self, symbol: str | None = None) -> list[OrderState]:
        return list(self._open_algo_orders)

    async def cancel_algo_order(self, *, client_algo_id: str | None = None, algo_id: str | None = None) -> dict[str, object]:
        if client_algo_id is not None:
            self.canceled_algo_ids.append(client_algo_id)
        return {"code": 200}

    async def cancel_all_open_orders(self, symbol: str) -> dict[str, object]:
        return {"code": 200}

    async def cancel_all_open_algo_orders(self, symbol: str) -> dict[str, object]:
        return {"code": 200}


def test_open_long_market_compiles_buy_long_market_order() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        await bridge.open_long_market(symbol="ETHUSDT", quantity="0.010", strategy_id="alpha")
        submitted = bridge.adapter.submitted  # type: ignore[attr-defined]
        assert len(submitted) == 1
        request = submitted[0]
        assert request.side == Side.BUY
        assert request.order_type == OrderType.MARKET
        assert request.position_side == PositionSide.LONG

    asyncio.run(_exercise())


def test_quantbridge_client_ids_are_restart_unique() -> None:
    async def _exercise() -> None:
        first = QuantBridge(adapter=RecordingAdapter(), account_id="main", session_tag="A1")
        second = QuantBridge(adapter=RecordingAdapter(), account_id="main", session_tag="B2")
        await first.open_long_market(symbol="ETHUSDT", quantity="0.010", strategy_id="alpha")
        await second.open_long_market(symbol="ETHUSDT", quantity="0.010", strategy_id="alpha")
        first_id = first.adapter.submitted[0].client_order_id  # type: ignore[attr-defined]
        second_id = second.adapter.submitted[0].client_order_id  # type: ignore[attr-defined]
        assert first_id is not None
        assert second_id is not None
        assert first_id != second_id
        assert "A1" in first_id
        assert "B2" in second_id

    asyncio.run(_exercise())


def test_submit_bracket_places_entry_then_two_protection_orders() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        entry = await bridge.open_long_market(symbol="ETHUSDT", quantity="0.010")
        assert entry.accepted is True

    asyncio.run(_exercise())

    async def _exercise_bracket() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        from qbridge.contracts.intents import OrderIntent

        receipt = await bridge.submit_bracket(
            entry=OrderIntent(
                account_id="main",
                venue="binance_usdm",
                symbol="ETHUSDT",
                side=Side.BUY,
                order_type=OrderType.MARKET,
                quantity="0.010",
                position_side=PositionSide.LONG,
            ),
            protection=ProtectionGroup(
                stop_loss=StopLossLeg(trigger_price="1900"),
                take_profit=TakeProfitLeg(trigger_price="2300"),
            ),
        )
        submitted = bridge.adapter.submitted  # type: ignore[attr-defined]
        assert len(submitted) == 3
        assert submitted[1].order_type == OrderType.STOP_MARKET
        assert submitted[2].order_type == OrderType.TAKE_PROFIT_MARKET
        assert receipt.protection_receipt.stop_loss_client_order_id is not None
        assert receipt.protection_receipt.take_profit_client_order_id is not None

    asyncio.run(_exercise_bracket())


def test_update_protection_cancels_existing_algo_orders_before_replacing() -> None:
    async def _exercise() -> None:
        adapter = RecordingAdapter()
        bridge = QuantBridge(adapter=adapter, account_id="main")
        receipt = await bridge.submit(
            UpdateProtectionIntent(
                account_id="main",
                venue="binance_usdm",
                symbol="ETHUSDT",
                position_side=PositionSide.LONG,
                existing_client_order_ids=("SL-1", "TP-1"),
                protection=ProtectionGroup(
                    stop_loss=StopLossLeg(trigger_price="1950"),
                    take_profit=TakeProfitLeg(trigger_price="2250"),
                ),
            )
        )
        assert adapter.canceled_algo_ids == ["SL-1", "TP-1"]
        assert isinstance(receipt, object)
        assert len(adapter.submitted) == 2

    asyncio.run(_exercise())


def test_cancel_protection_cleans_existing_orders_and_ignores_missing_ids() -> None:
    async def _exercise() -> None:
        adapter = RecordingAdapter()
        adapter._open_algo_orders = [
            OrderState(
                reference=OrderReference(
                    venue="binance_usdm",
                    symbol="ETHUSDT",
                    client_order_id="TP-1",
                    venue_order_id="1002",
                ),
                account_id="main",
                side=Side.SELL,
                order_type=OrderType.TAKE_PROFIT_MARKET,
                position_side=PositionSide.LONG,
                status=OrderStatus.ACCEPTED,
                quantity="0.010",
                stop_price="2250",
            )
        ]
        bridge = QuantBridge(adapter=adapter, account_id="main")
        canceled = await bridge.cancel_protection(symbol="ETHUSDT", client_order_ids=("SL-missing", "TP-1"))
        assert canceled == ("TP-1",)
        assert adapter.canceled_algo_ids == ["TP-1"]
        assert adapter.canceled_order_ids == []

    asyncio.run(_exercise())


def test_close_position_submits_reduce_side_market_order() -> None:
    async def _exercise() -> None:
        adapter = RecordingAdapter()
        bridge = QuantBridge(adapter=adapter, account_id="main")
        from qbridge.contracts.intents import ClosePositionIntent

        await bridge.close_position(
            ClosePositionIntent(
                account_id="main",
                venue="binance_usdm",
                symbol="ETHUSDT",
                position_side=PositionSide.LONG,
            )
        )
        request = adapter.submitted[0]
        assert request.side == Side.SELL
        assert request.order_type == OrderType.MARKET
        assert request.position_side == PositionSide.LONG

    asyncio.run(_exercise())


def test_account_state_returns_normalized_snapshot() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        snapshot = await bridge.get_account_state()
        assert snapshot.account_mode == AccountMode.HEDGE
        assert snapshot.total_unrealized_profit == Decimal("0.25")
        assert snapshot.assets[0].asset == "USDT"
        assert snapshot.positions[0].symbol == "ETHUSDT"

    asyncio.run(_exercise())


def test_order_history_includes_conditional_transport_when_requested() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        history = await bridge.get_order_history(symbol="ETHUSDT", include_protection=True)
        assert len(history) == 2
        assert {entry.transport for entry in history} == {OrderTransport.STANDARD, OrderTransport.CONDITIONAL}

    asyncio.run(_exercise())


def test_order_history_limit_is_applied_after_transport_merge() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        history = await bridge.get_order_history(symbol="ETHUSDT", include_protection=True, limit=1)
        assert len(history) == 1

    asyncio.run(_exercise())


def test_position_history_is_derived_from_trade_history() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        history = await bridge.get_position_history(symbol="ETHUSDT")
        assert len(history) == 1
        assert history[0].quantity_delta == Decimal("0.010")
        assert history[0].trade_id == "3001"

    asyncio.run(_exercise())


def test_realized_pnl_history_filters_income_records() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        history = await bridge.get_realized_pnl_history(symbol="ETHUSDT")
        assert len(history) == 1
        assert history[0].income_type == "REALIZED_PNL"
        assert history[0].income == Decimal("0.50")

    asyncio.run(_exercise())


def test_position_pnl_comes_from_current_positions() -> None:
    async def _exercise() -> None:
        bridge = QuantBridge(adapter=RecordingAdapter(), account_id="main")
        pnl = await bridge.get_position_pnl(symbol="ETHUSDT")
        assert len(pnl) == 1
        assert pnl[0].unrealized_pnl == Decimal("0")

    asyncio.run(_exercise())
