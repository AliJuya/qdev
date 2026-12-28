from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from qbridge.adapters.base import BaseBrokerAdapter
from qbridge.adapters.binance.capabilities import BINANCE_USDM_CAPABILITIES
from qbridge.adapters.binance.client import BinanceFuturesRestClient
from qbridge.adapters.binance.instruments import map_exchange_info_symbol
from qbridge.adapters.binance.mapper import (
    map_binance_balance,
    map_binance_account_state,
    map_binance_algo_history_entry,
    map_binance_algo_to_receipt,
    map_binance_algo_to_state,
    map_binance_income_record,
    map_binance_order_history_entry,
    map_binance_order_to_receipt,
    map_binance_order_to_state,
    map_binance_position,
    map_binance_trade_history_entry,
    map_fill_from_order,
    map_algo_order_request_to_binance_payload,
    map_order_request_to_binance_payload,
)
from qbridge.contracts.account_state import AccountStateSnapshot
from qbridge.contracts.balances import BalanceSnapshot
from qbridge.contracts.capabilities import BrokerCapabilities
from qbridge.contracts.events import (
    BalanceUpdated,
    BrokerDisconnected,
    BrokerReconnected,
    BridgeEvent,
    OrderAccepted,
    OrderCanceled,
    OrderFilled,
    OrderReplaced,
    PositionUpdated,
)
from qbridge.contracts.income import IncomeRecord
from qbridge.contracts.intents import CancelIntent, ReplaceIntent
from qbridge.contracts.instruments import InstrumentDefinition
from qbridge.contracts.order_history import OrderHistoryEntry
from qbridge.contracts.orders import OrderRequest, OrderState, SubmissionReceipt
from qbridge.contracts.positions import PositionSnapshot
from qbridge.contracts.reconciliation import ReconciliationItem, ReconciliationReport
from qbridge.contracts.trade_history import TradeHistoryEntry
from qbridge.core.enums import AccountMode, OrderType, PositionSide, ReconciliationStatus, Side
from qbridge.core.errors import CapabilityError, ContractError
from qbridge.core.time import to_unix_ms
from qbridge.events.bus import AsyncEventBus
from qbridge.instruments.precision import validate_order_precision


class BinanceUsdmAdapter(BaseBrokerAdapter):
    ALGO_ORDER_TYPES = {OrderType.STOP, OrderType.STOP_MARKET, OrderType.TAKE_PROFIT, OrderType.TAKE_PROFIT_MARKET, OrderType.TRAILING_STOP_MARKET}

    def __init__(self, *, account_id: str, client: BinanceFuturesRestClient, venue: str = "binance_usdm") -> None:
        super().__init__(venue=venue)
        self.account_id = account_id
        self.client = client
        self._event_bus = AsyncEventBus()
        self._instrument_cache: dict[str, InstrumentDefinition] = {}
        self._hedge_mode: bool | None = None
        self._connected = False

    @classmethod
    def from_python_secrets_file(
        cls,
        *,
        account_id: str,
        path: str | Path,
        venue: str = "binance_usdm",
        base_url: str = "https://fapi.binance.com",
    ) -> "BinanceUsdmAdapter":
        client = BinanceFuturesRestClient.from_python_secrets_file(path, base_url=base_url)
        return cls(account_id=account_id, client=client, venue=venue)

    async def connect(self) -> None:
        await self._refresh_position_mode()
        await self._refresh_instruments()
        self._connected = True
        await self._event_bus.publish(BrokerReconnected(venue=self.venue, account_id=self.account_id, details="connected"))

    async def disconnect(self) -> None:
        self._connected = False
        await self._event_bus.publish(BrokerDisconnected(venue=self.venue, account_id=self.account_id, reason="manual_disconnect"))
        await self._event_bus.close()

    async def submit_order(self, request: OrderRequest) -> SubmissionReceipt:
        await self._ensure_ready()
        hedge_mode = await self._is_hedge_mode()
        if hedge_mode and request.position_side == PositionSide.BOTH:
            raise ContractError("Binance hedge mode requires explicit LONG or SHORT position_side")
        instrument = await self._instrument_for(request.symbol)
        validation = validate_order_precision(request, instrument)
        if not validation.valid:
            raise ContractError("; ".join(validation.errors))

        response_type = "RESULT" if request.order_type.value == "market" else "ACK"
        if request.order_type in self.ALGO_ORDER_TYPES:
            payload = map_algo_order_request_to_binance_payload(request, hedge_mode=hedge_mode, response_type=response_type)
            raw = await asyncio.to_thread(self.client.place_algo_order, payload)
            receipt = map_binance_algo_to_receipt(raw, venue=self.venue, account_id=request.account_id, intent_id=request.client_order_id or "external")
            order_state = map_binance_algo_to_state(raw, venue=self.venue, account_id=request.account_id)
        else:
            payload = map_order_request_to_binance_payload(request, hedge_mode=hedge_mode, response_type=response_type)
            raw = await asyncio.to_thread(self.client.place_order, payload)
            receipt = map_binance_order_to_receipt(raw, venue=self.venue, account_id=request.account_id, intent_id=request.client_order_id or "external")
            order_state = map_binance_order_to_state(raw, venue=self.venue, account_id=request.account_id)
        await self._event_bus.publish(OrderAccepted(venue=self.venue, account_id=request.account_id, order_id=order_state.reference.order_id, order=order_state))
        fill = map_fill_from_order(raw, venue=self.venue, side=request.side)
        if fill is not None and order_state.status.value == "filled":
            await self._event_bus.publish(OrderFilled(venue=self.venue, account_id=request.account_id, order_id=order_state.reference.order_id, order=order_state, fill=fill))
        return receipt

    async def cancel_order(self, intent: CancelIntent) -> SubmissionReceipt:
        await self._ensure_ready()
        raw = await asyncio.to_thread(
            self.client.cancel_order,
            symbol=intent.symbol,
            order_id=int(intent.venue_order_id) if intent.venue_order_id is not None else None,
            orig_client_order_id=intent.client_order_id,
        )
        state = map_binance_order_to_state(raw, venue=self.venue, account_id=intent.account_id)
        await self._event_bus.publish(OrderCanceled(venue=self.venue, account_id=intent.account_id, order_id=state.reference.order_id, order=state))
        return SubmissionReceipt(intent_id=intent.intent_id, accepted=True, message="canceled")

    async def replace_order(self, intent: ReplaceIntent) -> SubmissionReceipt:
        await self._ensure_ready()
        current = await self.fetch_order(symbol=intent.symbol, client_order_id=intent.client_order_id, venue_order_id=intent.venue_order_id)
        if current.order_type.value != "limit":
            raise CapabilityError("Binance native modify is only supported here for limit orders")
        payload = {
            "symbol": intent.symbol,
            "side": current.side.value.upper(),
            "quantity": current.quantity,
            "price": intent.new_price or current.price,
            "orderId": current.reference.venue_order_id,
        }
        raw = await asyncio.to_thread(self.client.modify_order, payload)
        new_state = map_binance_order_to_state(raw, venue=self.venue, account_id=intent.account_id)
        await self._event_bus.publish(
            OrderReplaced(
                venue=self.venue,
                account_id=intent.account_id,
                order_id=new_state.reference.order_id,
                old_order=current,
                new_order=new_state,
            )
        )
        return SubmissionReceipt(intent_id=intent.intent_id, accepted=True, message="replaced")

    async def fetch_open_orders(self, account_id: str, symbol: str | None = None) -> list[OrderState]:
        await self._ensure_ready()
        raw = await asyncio.to_thread(self.client.get_open_orders, symbol)
        return [map_binance_order_to_state(item, venue=self.venue, account_id=account_id) for item in raw]

    async def fetch_positions(self, account_id: str) -> list[PositionSnapshot]:
        await self._ensure_ready()
        raw = await asyncio.to_thread(self.client.get_position_risk)
        positions = [map_binance_position(item, venue=self.venue, account_id=account_id) for item in raw]
        for position in positions:
            await self._event_bus.publish(PositionUpdated(venue=self.venue, account_id=account_id, position=position))
        return positions

    async def fetch_balances(self, account_id: str) -> list[BalanceSnapshot]:
        await self._ensure_ready()
        raw = await asyncio.to_thread(self.client.get_balance)
        balances = [map_binance_balance(item, venue=self.venue, account_id=account_id) for item in raw]
        for balance in balances:
            await self._event_bus.publish(BalanceUpdated(venue=self.venue, account_id=account_id, balance=balance))
        return balances

    async def fetch_account_state(self, account_id: str) -> AccountStateSnapshot:
        await self._ensure_ready()
        account_raw, positions_raw = await asyncio.gather(
            asyncio.to_thread(self.client.get_account_info),
            asyncio.to_thread(self.client.get_position_risk),
        )
        snapshot = map_binance_account_state(
            account_raw,
            venue=self.venue,
            account_id=account_id,
            account_mode=await self._account_mode(),
            position_details=positions_raw,
        )
        for asset in snapshot.assets:
            await self._event_bus.publish(
                BalanceUpdated(
                    venue=self.venue,
                    account_id=account_id,
                    balance=BalanceSnapshot(
                        account_id=asset.account_id,
                        venue=asset.venue,
                        asset=asset.asset,
                        wallet_balance=asset.wallet_balance,
                        available_balance=asset.available_balance,
                        cross_wallet_balance=asset.cross_wallet_balance,
                        unrealized_pnl=asset.unrealized_profit,
                        updated_at=asset.updated_at,
                    ),
                )
            )
        for position in snapshot.positions:
            await self._event_bus.publish(PositionUpdated(venue=self.venue, account_id=account_id, position=position))
        return snapshot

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
        await self._ensure_ready()
        start_ms = _optional_unix_ms(start_time)
        end_ms = _optional_unix_ms(end_time)
        standard_raw = await asyncio.to_thread(
            self.client.get_all_orders,
            symbol=symbol,
            start_time_ms=start_ms,
            end_time_ms=end_ms,
            limit=limit,
        )
        history = [map_binance_order_history_entry(item, venue=self.venue, account_id=account_id) for item in standard_raw]
        if include_protection:
            algo_raw = await asyncio.to_thread(
                self.client.get_all_algo_orders,
                symbol=symbol,
                start_time_ms=start_ms,
                end_time_ms=end_ms,
                limit=limit,
            )
            history.extend(
                map_binance_algo_history_entry(item, venue=self.venue, account_id=account_id)
                for item in algo_raw
            )
        history.sort(key=lambda item: item.created_at, reverse=True)
        return history[:limit]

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
        await self._ensure_ready()
        raw = await asyncio.to_thread(
            self.client.get_user_trades,
            symbol=symbol,
            start_time_ms=_optional_unix_ms(start_time),
            end_time_ms=_optional_unix_ms(end_time),
            from_id=from_id,
            limit=limit,
        )
        trades = [map_binance_trade_history_entry(item, venue=self.venue, account_id=account_id) for item in raw]
        trades.sort(key=lambda item: item.occurred_at, reverse=True)
        return trades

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
        await self._ensure_ready()
        raw = await asyncio.to_thread(
            self.client.get_income_history,
            symbol=symbol,
            income_type=income_type,
            start_time_ms=_optional_unix_ms(start_time),
            end_time_ms=_optional_unix_ms(end_time),
            page=page,
            limit=limit,
        )
        income = [map_binance_income_record(item, venue=self.venue, account_id=account_id) for item in raw]
        income.sort(key=lambda item: item.occurred_at, reverse=True)
        return income

    async def reconcile(self, account_id: str) -> ReconciliationReport:
        balances = await self.fetch_balances(account_id)
        positions = await self.fetch_positions(account_id)
        items = [
            ReconciliationItem(domain="balances", key=item.asset, status=ReconciliationStatus.CLEAN)
            for item in balances
        ]
        items.extend(
            ReconciliationItem(domain="positions", key=item.symbol, status=ReconciliationStatus.CLEAN)
            for item in positions
        )
        return ReconciliationReport(account_id=account_id, venue=self.venue, status=ReconciliationStatus.CLEAN, items=tuple(items))

    async def load_instruments(self) -> list[InstrumentDefinition]:
        await self._refresh_instruments()
        return list(self._instrument_cache.values())

    async def capabilities(self) -> BrokerCapabilities:
        return BINANCE_USDM_CAPABILITIES

    def stream_events(self) -> AsyncIterator[BridgeEvent]:
        return self._event_bus.subscribe()

    async def fetch_order(self, *, symbol: str, client_order_id: str | None = None, venue_order_id: str | None = None) -> OrderState:
        await self._ensure_ready()
        raw = await asyncio.to_thread(
            self.client.get_order,
            symbol=symbol,
            order_id=int(venue_order_id) if venue_order_id is not None else None,
            orig_client_order_id=client_order_id,
        )
        return map_binance_order_to_state(raw, venue=self.venue, account_id=self.account_id)

    async def fetch_price(self, symbol: str) -> Decimal:
        raw = await asyncio.to_thread(self.client.get_price_ticker, symbol)
        return Decimal(str(raw["price"]))

    async def fetch_mark_price(self, symbol: str) -> Decimal:
        raw = await asyncio.to_thread(self.client.get_mark_price, symbol)
        return Decimal(str(raw["markPrice"]))

    async def cancel_all_open_orders(self, symbol: str) -> dict[str, object]:
        await self._ensure_ready()
        return await asyncio.to_thread(self.client.cancel_all_open_orders, symbol=symbol)

    async def fetch_open_algo_orders(self, symbol: str | None = None) -> list[OrderState]:
        await self._ensure_ready()
        raw = await asyncio.to_thread(self.client.get_open_algo_orders, symbol=symbol)
        return [map_binance_algo_to_state(item, venue=self.venue, account_id=self.account_id) for item in raw]

    async def cancel_algo_order(self, *, client_algo_id: str | None = None, algo_id: str | None = None) -> dict[str, object]:
        await self._ensure_ready()
        return await asyncio.to_thread(
            self.client.cancel_algo_order,
            algo_id=int(algo_id) if algo_id is not None else None,
            client_algo_id=client_algo_id,
        )

    async def cancel_all_open_algo_orders(self, symbol: str) -> dict[str, object]:
        await self._ensure_ready()
        return await asyncio.to_thread(self.client.cancel_all_algo_open_orders, symbol=symbol)

    async def set_leverage(self, *, symbol: str, leverage: int) -> dict[str, object]:
        await self._ensure_ready()
        return await asyncio.to_thread(self.client.change_initial_leverage, symbol=symbol, leverage=leverage)

    async def is_hedge_mode(self) -> bool:
        return await self._is_hedge_mode()

    async def _account_mode(self) -> AccountMode:
        return AccountMode.HEDGE if await self._is_hedge_mode() else AccountMode.ONE_WAY

    async def _is_hedge_mode(self) -> bool:
        if self._hedge_mode is None:
            await self._refresh_position_mode()
        return bool(self._hedge_mode)

    async def _refresh_position_mode(self) -> None:
        raw = await asyncio.to_thread(self.client.get_position_mode)
        self._hedge_mode = bool(raw["dualSidePosition"])

    async def _refresh_instruments(self) -> None:
        raw = await asyncio.to_thread(self.client.get_exchange_info)
        self._instrument_cache = {
            item["symbol"]: map_exchange_info_symbol(item, venue=self.venue)
            for item in raw.get("symbols", [])
        }

    async def _instrument_for(self, symbol: str) -> InstrumentDefinition:
        if symbol not in self._instrument_cache:
            await self._refresh_instruments()
        try:
            return self._instrument_cache[symbol]
        except KeyError as exc:
            raise ContractError(f"unknown instrument for venue {self.venue}: {symbol}") from exc

    async def _ensure_ready(self) -> None:
        if not self._connected:
            await self.connect()


def _optional_unix_ms(value: datetime | str | None) -> int | None:
    if value is None:
        return None
    return to_unix_ms(value)
