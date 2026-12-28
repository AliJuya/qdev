from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from qbridge.adapters.binance import BinanceUsdmAdapter
from qbridge.adapters.protocol import BrokerAdapter
from qbridge.config.loader import load_profile
from qbridge.contracts.account_state import AccountStateSnapshot, PositionPnlSnapshot
from qbridge.contracts.balances import BalanceSnapshot
from qbridge.contracts.events import BridgeEvent
from qbridge.contracts.income import IncomeRecord
from qbridge.contracts.intents import (
    BracketIntent,
    CancelIntent,
    ClosePositionIntent,
    ExecutionIntent,
    OrderIntent,
    ReplaceIntent,
    ScaleInIntent,
    ScaleOutIntent,
    UpdateProtectionIntent,
)
from qbridge.contracts.order_history import OrderHistoryEntry
from qbridge.contracts.orders import OrderRequest, OrderState, SubmissionReceipt
from qbridge.contracts.position_history import PositionHistoryEntry
from qbridge.contracts.positions import PositionSnapshot
from qbridge.contracts.protection import ProtectionGroup, ProtectionSubmissionReceipt, ProtectionTarget
from qbridge.contracts.reconciliation import ReconciliationReport
from qbridge.contracts.trade_history import TradeHistoryEntry
from qbridge.contracts.workflow import BracketSubmissionReceipt
from qbridge.core.enums import OrderType, PositionSide, Side, TimeInForce
from qbridge.core.errors import CapabilityError, ConfigurationError, ContractError


class QuantBridge:
    """Concrete broker control surface with Binance-backed workflows."""

    def __init__(
        self,
        *,
        adapter: BrokerAdapter,
        account_id: str,
        system_tag: str = "QB",
        session_tag: str | None = None,
    ) -> None:
        self.adapter = adapter
        self.account_id = account_id
        self.system_tag = "".join(ch for ch in system_tag.upper() if ch.isalnum())[:4] or "QB"
        self.session_tag = "".join(ch for ch in (session_tag or uuid4().hex[:8]).upper() if ch.isalnum())[:8] or "SESSION"
        self._sequence = 0

    @classmethod
    def from_profile(cls, profile_name: str, *, root: str | Path = ".") -> "QuantBridge":
        profile = load_profile(profile_name, root=root)
        adapter_name = profile.adapter.lower()
        options = profile.options
        if adapter_name not in {"binance", "binance_usdm"}:
            raise ConfigurationError(f"unsupported profile adapter: {profile.adapter}")
        secrets_file = profile.credentials_ref or options.get("secrets_file")
        if not secrets_file:
            raise ConfigurationError("binance profile requires credentials_ref or options.secrets_file")
        adapter = BinanceUsdmAdapter.from_python_secrets_file(
            account_id=profile.account_id,
            path=secrets_file,
            venue=profile.venue,
            base_url=options.get("base_url", "https://fapi.binance.com"),
        )
        return cls(adapter=adapter, account_id=profile.account_id)

    @classmethod
    def from_binance_secrets_file(
        cls,
        *,
        account_id: str,
        path: str | Path,
        venue: str = "binance_usdm",
        base_url: str = "https://fapi.binance.com",
    ) -> "QuantBridge":
        adapter = BinanceUsdmAdapter.from_python_secrets_file(
            account_id=account_id,
            path=path,
            venue=venue,
            base_url=base_url,
        )
        return cls(adapter=adapter, account_id=account_id)

    async def connect(self) -> None:
        await self.adapter.connect()

    async def disconnect(self) -> None:
        await self.adapter.disconnect()

    async def submit(
        self,
        intent: ExecutionIntent,
    ) -> SubmissionReceipt | ProtectionSubmissionReceipt | BracketSubmissionReceipt:
        if isinstance(intent, OrderIntent):
            return await self._submit_order_intent(intent)
        if isinstance(intent, BracketIntent):
            return await self._submit_bracket_intent(intent)
        if isinstance(intent, UpdateProtectionIntent):
            return await self._update_protection_intent(intent)
        if isinstance(intent, ScaleInIntent):
            return await self._submit_order_intent(intent.order)
        if isinstance(intent, ScaleOutIntent):
            return await self._submit_order_intent(intent.order)
        raise CapabilityError(f"unsupported intent type for submit(): {type(intent).__name__}")

    async def cancel(self, intent: CancelIntent) -> SubmissionReceipt:
        return await self.adapter.cancel_order(intent)

    async def replace(self, intent: ReplaceIntent) -> SubmissionReceipt:
        return await self.adapter.replace_order(intent)

    async def close_position(self, intent: ClosePositionIntent) -> SubmissionReceipt:
        position = await self._resolve_position(intent.symbol, intent.position_side)
        quantity = intent.quantity if intent.quantity is not None else abs(position.quantity)
        if quantity <= Decimal("0"):
            raise ContractError(f"no open position to close for {intent.symbol} {intent.position_side.value}")
        side = self._closing_side_for_position(intent.position_side, position.quantity)
        request = OrderRequest(
            account_id=intent.account_id,
            venue=intent.venue,
            symbol=intent.symbol,
            side=side,
            order_type=OrderType.MARKET,
            quantity=quantity,
            position_side=intent.position_side,
            reduce_only=not await self._is_hedge_mode(),
            client_order_id=self._next_client_id("close"),
        )
        return await self.adapter.submit_order(request)

    async def get_positions(self, account_id: str | None = None) -> list[PositionSnapshot]:
        return await self.adapter.fetch_positions(account_id or self.account_id)

    async def get_balances(self, account_id: str | None = None) -> list[BalanceSnapshot]:
        return await self.adapter.fetch_balances(account_id or self.account_id)

    async def get_account_state(self, account_id: str | None = None) -> AccountStateSnapshot:
        return await self.adapter.fetch_account_state(account_id or self.account_id)

    async def get_open_orders(self, account_id: str | None = None, symbol: str | None = None) -> list[OrderState]:
        return await self.adapter.fetch_open_orders(account_id or self.account_id, symbol)

    async def get_order_history(
        self,
        *,
        symbol: str,
        account_id: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        include_protection: bool = True,
    ) -> list[OrderHistoryEntry]:
        return await self.adapter.fetch_order_history(
            account_id or self.account_id,
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            include_protection=include_protection,
        )

    async def get_trade_history(
        self,
        *,
        symbol: str,
        account_id: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        from_id: int | None = None,
    ) -> list[TradeHistoryEntry]:
        return await self.adapter.fetch_trade_history(
            account_id or self.account_id,
            symbol=symbol,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            from_id=from_id,
        )

    async def get_income_history(
        self,
        *,
        account_id: str | None = None,
        symbol: str | None = None,
        income_type: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        page: int | None = None,
    ) -> list[IncomeRecord]:
        return await self.adapter.fetch_income_history(
            account_id or self.account_id,
            symbol=symbol,
            income_type=income_type,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            page=page,
        )

    async def get_realized_pnl_history(
        self,
        *,
        account_id: str | None = None,
        symbol: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        page: int | None = None,
    ) -> list[IncomeRecord]:
        return await self.get_income_history(
            account_id=account_id,
            symbol=symbol,
            income_type="REALIZED_PNL",
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            page=page,
        )

    async def get_position_history(
        self,
        *,
        symbol: str,
        account_id: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        limit: int = 100,
        from_id: int | None = None,
    ) -> list[PositionHistoryEntry]:
        trades = await self.get_trade_history(
            symbol=symbol,
            account_id=account_id,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            from_id=from_id,
        )
        return [self._trade_to_position_history(trade) for trade in trades]

    async def get_position_pnl(
        self,
        *,
        account_id: str | None = None,
        symbol: str | None = None,
    ) -> list[PositionPnlSnapshot]:
        positions = await self.get_positions(account_id=account_id)
        pnl = [self._position_to_pnl_snapshot(position) for position in positions if position.quantity != Decimal("0")]
        if symbol is None:
            return pnl
        normalized = symbol.upper()
        return [item for item in pnl if item.symbol == normalized]

    async def get_open_protection_orders(self, symbol: str | None = None) -> list[OrderState]:
        if not hasattr(self.adapter, "fetch_open_algo_orders"):
            raise CapabilityError("adapter does not expose protection-order transport")
        return await self.adapter.fetch_open_algo_orders(symbol)  # type: ignore[attr-defined]

    async def reconcile(self, account_id: str | None = None) -> ReconciliationReport:
        return await self.adapter.reconcile(account_id or self.account_id)

    def events(self) -> AsyncIterator[BridgeEvent]:
        return self.adapter.stream_events()

    async def set_leverage(self, *, symbol: str, leverage: int) -> dict[str, object]:
        if not hasattr(self.adapter, "set_leverage"):
            raise CapabilityError("adapter does not support leverage changes")
        return await self.adapter.set_leverage(symbol=symbol, leverage=leverage)  # type: ignore[attr-defined]

    async def buy_market(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        strategy_id: str | None = None,
        signal_id: str | None = None,
        position_side: PositionSide | None = None,
    ) -> SubmissionReceipt:
        return await self._submit_order_intent(
            OrderIntent(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=Side.BUY,
                order_type=OrderType.MARKET,
                quantity=quantity,
                strategy_id=strategy_id,
                signal_id=signal_id,
                position_side=position_side or await self._default_position_side_for_side(Side.BUY),
            )
        )

    async def sell_market(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        strategy_id: str | None = None,
        signal_id: str | None = None,
        position_side: PositionSide | None = None,
    ) -> SubmissionReceipt:
        return await self._submit_order_intent(
            OrderIntent(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=Side.SELL,
                order_type=OrderType.MARKET,
                quantity=quantity,
                strategy_id=strategy_id,
                signal_id=signal_id,
                position_side=position_side or await self._default_position_side_for_side(Side.SELL),
            )
        )

    async def buy_limit(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        price: Decimal | str,
        time_in_force: TimeInForce = TimeInForce.GTC,
        strategy_id: str | None = None,
        signal_id: str | None = None,
        position_side: PositionSide | None = None,
        post_only: bool = False,
    ) -> SubmissionReceipt:
        return await self._submit_order_intent(
            OrderIntent(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=Side.BUY,
                order_type=OrderType.LIMIT,
                quantity=quantity,
                price=price,
                time_in_force=time_in_force,
                strategy_id=strategy_id,
                signal_id=signal_id,
                position_side=position_side or await self._default_position_side_for_side(Side.BUY),
                post_only=post_only,
            )
        )

    async def sell_limit(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        price: Decimal | str,
        time_in_force: TimeInForce = TimeInForce.GTC,
        strategy_id: str | None = None,
        signal_id: str | None = None,
        position_side: PositionSide | None = None,
        post_only: bool = False,
    ) -> SubmissionReceipt:
        return await self._submit_order_intent(
            OrderIntent(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=Side.SELL,
                order_type=OrderType.LIMIT,
                quantity=quantity,
                price=price,
                time_in_force=time_in_force,
                strategy_id=strategy_id,
                signal_id=signal_id,
                position_side=position_side or await self._default_position_side_for_side(Side.SELL),
                post_only=post_only,
            )
        )

    async def open_long_market(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        strategy_id: str | None = None,
        signal_id: str | None = None,
    ) -> SubmissionReceipt:
        return await self.buy_market(
            symbol=symbol,
            quantity=quantity,
            strategy_id=strategy_id,
            signal_id=signal_id,
            position_side=await self._long_position_side(),
        )

    async def open_short_market(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        strategy_id: str | None = None,
        signal_id: str | None = None,
    ) -> SubmissionReceipt:
        return await self.sell_market(
            symbol=symbol,
            quantity=quantity,
            strategy_id=strategy_id,
            signal_id=signal_id,
            position_side=await self._short_position_side(),
        )

    async def open_long_limit(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        price: Decimal | str,
        time_in_force: TimeInForce = TimeInForce.GTC,
        strategy_id: str | None = None,
        signal_id: str | None = None,
        post_only: bool = False,
    ) -> SubmissionReceipt:
        return await self.buy_limit(
            symbol=symbol,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            strategy_id=strategy_id,
            signal_id=signal_id,
            position_side=await self._long_position_side(),
            post_only=post_only,
        )

    async def open_short_limit(
        self,
        *,
        symbol: str,
        quantity: Decimal | str,
        price: Decimal | str,
        time_in_force: TimeInForce = TimeInForce.GTC,
        strategy_id: str | None = None,
        signal_id: str | None = None,
        post_only: bool = False,
    ) -> SubmissionReceipt:
        return await self.sell_limit(
            symbol=symbol,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            strategy_id=strategy_id,
            signal_id=signal_id,
            position_side=await self._short_position_side(),
            post_only=post_only,
        )

    async def submit_bracket(
        self,
        *,
        entry: OrderIntent,
        protection: ProtectionGroup,
    ) -> BracketSubmissionReceipt:
        return await self._submit_bracket_intent(
            BracketIntent(
                account_id=entry.account_id,
                venue=entry.venue,
                strategy_id=entry.strategy_id,
                signal_id=entry.signal_id,
                entry=entry,
                protection=protection,
            )
        )

    async def attach_protection(
        self,
        *,
        symbol: str,
        position_side: PositionSide,
        protection: ProtectionGroup,
        quantity: Decimal | str | None = None,
        canceled_client_order_ids: tuple[str, ...] = (),
    ) -> ProtectionSubmissionReceipt:
        resolved_quantity = await self._resolve_protection_quantity(symbol, position_side, quantity)
        target = ProtectionTarget(
            venue=self.adapter.venue,
            account_id=self.account_id,
            symbol=symbol,
            position_side=position_side,
            quantity=resolved_quantity,
        )
        stop_id = tp_id = trailing_id = None
        if protection.stop_loss is not None:
            stop_request = OrderRequest(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=self._protection_side(position_side),
                order_type=protection.stop_loss.order_type,
                quantity=resolved_quantity,
                stop_price=protection.stop_loss.trigger_price,
                price=protection.stop_loss.limit_price,
                position_side=position_side,
                reduce_only=protection.stop_loss.reduce_only and not await self._is_hedge_mode(),
                client_order_id=self._next_client_id("sl"),
                metadata={"workingType": "MARK_PRICE"},
            )
            await self.adapter.submit_order(stop_request)
            stop_id = stop_request.client_order_id
        if protection.take_profit is not None:
            tp_request = OrderRequest(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=self._protection_side(position_side),
                order_type=protection.take_profit.order_type,
                quantity=resolved_quantity,
                stop_price=protection.take_profit.trigger_price,
                price=protection.take_profit.limit_price,
                position_side=position_side,
                reduce_only=protection.take_profit.reduce_only and not await self._is_hedge_mode(),
                client_order_id=self._next_client_id("tp"),
                metadata={"workingType": "MARK_PRICE"},
            )
            await self.adapter.submit_order(tp_request)
            tp_id = tp_request.client_order_id
        if protection.trailing_stop is not None:
            trailing_request = OrderRequest(
                account_id=self.account_id,
                venue=self.adapter.venue,
                symbol=symbol,
                side=self._protection_side(position_side),
                order_type=OrderType.TRAILING_STOP_MARKET,
                quantity=resolved_quantity,
                position_side=position_side,
                reduce_only=protection.trailing_stop.reduce_only and not await self._is_hedge_mode(),
                client_order_id=self._next_client_id("trail"),
                metadata={
                    "workingType": "MARK_PRICE",
                    "callbackRate": protection.trailing_stop.callback_rate,
                    "activatePrice": protection.trailing_stop.activation_price,
                },
            )
            await self.adapter.submit_order(trailing_request)
            trailing_id = trailing_request.client_order_id
        return ProtectionSubmissionReceipt(
            target=target,
            stop_loss_client_order_id=stop_id,
            take_profit_client_order_id=tp_id,
            trailing_stop_client_order_id=trailing_id,
            canceled_client_order_ids=canceled_client_order_ids,
        )

    async def update_protection(
        self,
        *,
        symbol: str,
        position_side: PositionSide,
        protection: ProtectionGroup,
        quantity: Decimal | str | None = None,
        existing_client_order_ids: tuple[str, ...] = (),
    ) -> ProtectionSubmissionReceipt:
        canceled = await self.cancel_protection(symbol=symbol, client_order_ids=existing_client_order_ids) if existing_client_order_ids else ()
        return await self.attach_protection(
            symbol=symbol,
            position_side=position_side,
            protection=protection,
            quantity=quantity,
            canceled_client_order_ids=canceled,
        )

    async def cancel_protection(self, *, symbol: str, client_order_ids: tuple[str, ...]) -> tuple[str, ...]:
        if not client_order_ids:
            return ()
        canceled: list[str] = []
        pending = list(dict.fromkeys(client_order_ids))
        open_standard_ids: set[str] = set()
        open_algo_ids: set[str] = set()

        try:
            for order in await self.get_open_orders(symbol=symbol):
                client_order_id = order.reference.client_order_id
                if client_order_id:
                    open_standard_ids.add(client_order_id)
        except Exception:
            open_standard_ids = set()

        if hasattr(self.adapter, "fetch_open_algo_orders"):
            try:
                for order in await self.get_open_protection_orders(symbol=symbol):
                    client_order_id = order.reference.client_order_id
                    if client_order_id:
                        open_algo_ids.add(client_order_id)
            except Exception:
                open_algo_ids = set()

        for client_order_id in pending:
            if client_order_id in open_standard_ids:
                if await self._try_cancel_standard_order(symbol=symbol, client_order_id=client_order_id):
                    canceled.append(client_order_id)
                    continue
            if client_order_id in open_algo_ids:
                if await self._try_cancel_algo_order(client_order_id=client_order_id):
                    canceled.append(client_order_id)
                    continue
            if open_standard_ids or open_algo_ids:
                continue
            if await self._try_cancel_algo_order(client_order_id=client_order_id):
                canceled.append(client_order_id)
                continue
            if await self._try_cancel_standard_order(symbol=symbol, client_order_id=client_order_id):
                canceled.append(client_order_id)
                continue
        return tuple(canceled)

    async def cancel_all_orders(self, *, symbol: str) -> dict[str, object]:
        if not hasattr(self.adapter, "cancel_all_open_orders"):
            raise CapabilityError("adapter does not support cancel_all_orders")
        return await self.adapter.cancel_all_open_orders(symbol)  # type: ignore[attr-defined]

    async def cancel_all_protection_orders(self, *, symbol: str) -> dict[str, object]:
        if not hasattr(self.adapter, "cancel_all_open_algo_orders"):
            raise CapabilityError("adapter does not support cancel_all_protection_orders")
        return await self.adapter.cancel_all_open_algo_orders(symbol)  # type: ignore[attr-defined]

    async def _submit_order_intent(self, intent: OrderIntent) -> SubmissionReceipt:
        client_order_id = intent.client_order_id or self._next_client_id(intent.strategy_id or "ord")
        request = OrderRequest(
            account_id=intent.account_id,
            venue=intent.venue,
            symbol=intent.symbol,
            side=intent.side,
            order_type=intent.order_type,
            quantity=intent.quantity,
            price=intent.price,
            stop_price=intent.stop_price,
            time_in_force=intent.time_in_force,
            position_side=intent.position_side if intent.position_side != PositionSide.BOTH else await self._default_position_side_for_side(intent.side),
            reduce_only=intent.reduce_only,
            post_only=intent.post_only,
            client_order_id=client_order_id,
            metadata=intent.metadata,
        )
        return await self.adapter.submit_order(request)

    async def _submit_bracket_intent(self, intent: BracketIntent) -> BracketSubmissionReceipt:
        if intent.entry.order_type != OrderType.MARKET:
            raise CapabilityError("BracketIntent currently supports market entries only. Use limit entry plus attach_protection after fill.")
        entry_receipt = await self._submit_order_intent(intent.entry)
        protection_receipt = await self.attach_protection(
            symbol=intent.entry.symbol,
            position_side=intent.entry.position_side if intent.entry.position_side != PositionSide.BOTH else await self._default_position_side_for_side(intent.entry.side),
            quantity=intent.entry.quantity,
            protection=intent.protection,
        )
        return BracketSubmissionReceipt(entry_receipt=entry_receipt, protection_receipt=protection_receipt)

    async def _update_protection_intent(self, intent: UpdateProtectionIntent) -> ProtectionSubmissionReceipt:
        position_side = intent.position_side
        if position_side == PositionSide.BOTH:
            position_side = (await self._resolve_position(intent.symbol, PositionSide.BOTH)).position_side
        return await self.update_protection(
            symbol=intent.symbol,
            position_side=position_side,
            protection=intent.protection,
            quantity=intent.quantity,
            existing_client_order_ids=intent.existing_client_order_ids,
        )

    async def _try_cancel_standard_order(self, *, symbol: str, client_order_id: str) -> bool:
        try:
            await self.cancel(
                CancelIntent(
                    account_id=self.account_id,
                    venue=self.adapter.venue,
                    symbol=symbol,
                    client_order_id=client_order_id,
                )
            )
        except Exception as exc:
            if self._is_missing_order_error(exc):
                return False
            raise
        return True

    async def _try_cancel_algo_order(self, *, client_order_id: str) -> bool:
        if not hasattr(self.adapter, "cancel_algo_order"):
            return False
        try:
            await self.adapter.cancel_algo_order(client_algo_id=client_order_id)  # type: ignore[attr-defined]
        except Exception as exc:
            if self._is_missing_order_error(exc):
                return False
            raise
        return True

    @staticmethod
    def _is_missing_order_error(exc: Exception) -> bool:
        code = getattr(exc, "code", None)
        return code in {-2011, -2013, -2021}

    async def _resolve_position(self, symbol: str, position_side: PositionSide) -> PositionSnapshot:
        positions = await self.adapter.fetch_positions(self.account_id)
        for position in positions:
            if position.symbol == symbol and position.position_side == position_side and position.quantity != 0:
                return position
        if position_side == PositionSide.BOTH:
            for position in positions:
                if position.symbol == symbol and position.quantity != 0:
                    return position
        raise ContractError(f"no position found for {symbol} {position_side.value}")

    async def _resolve_protection_quantity(
        self,
        symbol: str,
        position_side: PositionSide,
        quantity: Decimal | str | None,
    ) -> Decimal:
        if quantity is not None:
            return Decimal(str(quantity))
        position = await self._resolve_position(symbol, position_side)
        return abs(position.quantity)

    async def _is_hedge_mode(self) -> bool:
        if hasattr(self.adapter, "is_hedge_mode"):
            return await self.adapter.is_hedge_mode()  # type: ignore[attr-defined]
        return False

    async def _default_position_side_for_side(self, side: Side) -> PositionSide:
        if not await self._is_hedge_mode():
            return PositionSide.BOTH
        return PositionSide.LONG if side == Side.BUY else PositionSide.SHORT

    async def _long_position_side(self) -> PositionSide:
        return PositionSide.LONG if await self._is_hedge_mode() else PositionSide.BOTH

    async def _short_position_side(self) -> PositionSide:
        return PositionSide.SHORT if await self._is_hedge_mode() else PositionSide.BOTH

    def _closing_side_for_position(self, position_side: PositionSide, quantity: Decimal) -> Side:
        if position_side == PositionSide.LONG:
            return Side.SELL
        if position_side == PositionSide.SHORT:
            return Side.BUY
        return Side.SELL if quantity > 0 else Side.BUY

    def _protection_side(self, position_side: PositionSide) -> Side:
        if position_side == PositionSide.LONG:
            return Side.SELL
        if position_side == PositionSide.SHORT:
            return Side.BUY
        raise ContractError("protection orders require explicit LONG or SHORT position_side")

    def _next_client_id(self, label: str) -> str:
        self._sequence += 1
        safe_label = "".join(ch for ch in label.upper() if ch.isalnum())[:8] or "ORD"
        return f"{self.system_tag}{self.session_tag}{self._sequence:06d}{safe_label}"[:35]

    @staticmethod
    def _trade_to_position_history(trade: TradeHistoryEntry) -> PositionHistoryEntry:
        quantity_delta = trade.quantity if QuantBridge._is_position_increase(trade.side, trade.position_side) else -trade.quantity
        return PositionHistoryEntry(
            account_id=trade.account_id,
            venue=trade.venue,
            symbol=trade.symbol,
            position_side=trade.position_side,
            side=trade.side,
            quantity_delta=quantity_delta,
            execution_price=trade.price,
            quote_quantity=trade.quote_quantity,
            realized_pnl=trade.realized_pnl,
            fee_amount=trade.fee_amount,
            fee_asset=trade.fee_asset,
            order_id=trade.order_id,
            trade_id=trade.trade_id,
            occurred_at=trade.occurred_at,
        )

    @staticmethod
    def _position_to_pnl_snapshot(position: PositionSnapshot) -> PositionPnlSnapshot:
        return PositionPnlSnapshot(
            account_id=position.account_id,
            venue=position.venue,
            symbol=position.symbol,
            unrealized_pnl=position.unrealized_pnl or Decimal("0"),
            realized_pnl=position.realized_pnl,
            updated_at=position.updated_at,
        )

    @staticmethod
    def _is_position_increase(side: Side, position_side: PositionSide) -> bool:
        if position_side == PositionSide.SHORT:
            return side == Side.SELL
        return side == Side.BUY
