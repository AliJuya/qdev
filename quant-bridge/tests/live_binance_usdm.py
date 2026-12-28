from __future__ import annotations

import asyncio
import json
import os
import traceback
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_UP
from pathlib import Path
from typing import Awaitable, Callable

from qbridge.adapters.binance import BinanceUsdmAdapter
from qbridge.contracts.intents import CancelIntent, ReplaceIntent
from qbridge.contracts.orders import OrderRequest
from qbridge.core.decimal import quantize_to_step
from qbridge.core.enums import OrderType, PositionSide, Side, TimeInForce


SECRETS_FILE = Path(os.environ.get("QB_BINANCE_SECRET_FILE", r"C:\vscodedev\Q_Syntheke\synth.py"))
ACCOUNT_ID = os.environ.get("QB_BINANCE_ACCOUNT_ID", "main")
SYMBOL = os.environ.get("QB_BINANCE_TEST_SYMBOL", "ETHUSDT").upper()
REPORT_PATH = Path(os.environ.get("QB_BINANCE_REPORT_PATH", "tests/live_binance_usdm_report.json"))


@dataclass(slots=True)
class CaseResult:
    name: str
    passed: bool
    details: dict[str, object] = field(default_factory=dict)
    error: str | None = None


@dataclass(slots=True)
class LiveReport:
    started_at: str
    finished_at: str | None = None
    venue: str = "binance_usdm"
    symbol: str = SYMBOL
    account_id: str = ACCOUNT_ID
    hedge_mode: bool | None = None
    mark_price: str | None = None
    quantity: str | None = None
    leverage: int | None = None
    cases: list[CaseResult] = field(default_factory=list)

    def add(self, result: CaseResult) -> None:
        self.cases.append(result)


class BinanceLiveHarness:
    def __init__(self) -> None:
        self.adapter = BinanceUsdmAdapter.from_python_secrets_file(account_id=ACCOUNT_ID, path=SECRETS_FILE)
        self.instrument = None
        self.tick_size = Decimal("0.01")
        self.step_size = Decimal("0.001")
        self.market_quantity = Decimal("0.001")
        self.mark_price = Decimal("0")
        self.hedge_mode = False
        self.min_notional = Decimal("0")
        self.target_leverage = 10
        self._sequence = 0

    async def prepare(self) -> dict[str, object]:
        await self.adapter.connect()
        self.hedge_mode = await self.adapter.is_hedge_mode()
        instruments = await self.adapter.load_instruments()
        self.instrument = next(item for item in instruments if item.instrument.symbol == SYMBOL)
        self.tick_size = Decimal(str(self.instrument.constraints.price_filter.tick_size))
        lot_filter = self.instrument.constraints.market_lot_size_filter or self.instrument.constraints.lot_size_filter
        self.step_size = Decimal(str(lot_filter.step_size))
        self.min_notional = Decimal(str(self.instrument.constraints.min_notional_filter.notional))
        self.mark_price = await self.adapter.fetch_mark_price(SYMBOL)
        leverage_payload = await self.adapter.set_leverage(symbol=SYMBOL, leverage=self.target_leverage)
        self.market_quantity = self._minimum_quantity_for_price(self.mark_price)
        await self.cleanup()
        return {
            "hedge_mode": self.hedge_mode,
            "tick_size": format(self.tick_size, "f"),
            "step_size": format(self.step_size, "f"),
            "market_quantity": format(self.market_quantity, "f"),
            "min_notional": format(self.min_notional, "f"),
            "mark_price": format(self.mark_price, "f"),
            "leverage_response": leverage_payload,
        }

    async def shutdown(self) -> None:
        try:
            await self.cleanup()
        finally:
            await self.adapter.disconnect()

    async def cleanup(self) -> dict[str, object]:
        canceled = await self.adapter.cancel_all_open_orders(SYMBOL)
        canceled_algo = await self.adapter.cancel_all_open_algo_orders(SYMBOL)
        flattened: list[dict[str, object]] = []
        positions = await self.adapter.fetch_positions(ACCOUNT_ID)
        for position in positions:
            if position.symbol != SYMBOL or position.quantity == 0:
                continue
            side = Side.SELL if position.quantity > 0 else Side.BUY
            request = OrderRequest(
                account_id=ACCOUNT_ID,
                venue=self.adapter.venue,
                symbol=SYMBOL,
                side=side,
                order_type=OrderType.MARKET,
                quantity=abs(position.quantity),
                position_side=position.position_side if self.hedge_mode else PositionSide.BOTH,
                reduce_only=not self.hedge_mode,
                client_order_id=self._next_id("cleanup"),
            )
            receipt = await self.adapter.submit_order(request)
            flattened.append(
                {
                    "side": side.value,
                    "position_side": position.position_side.value,
                    "quantity": format(abs(position.quantity), "f"),
                    "client_order_id": request.client_order_id,
                    "accepted": receipt.accepted,
                }
            )
        return {"cancel_all": canceled, "cancel_all_algo": canceled_algo, "flattened": flattened}

    async def preflight_reads(self) -> dict[str, object]:
        balances = await self.adapter.fetch_balances(ACCOUNT_ID)
        usdt_balance = next((item for item in balances if item.asset == "USDT"), None)
        positions = await self.adapter.fetch_positions(ACCOUNT_ID)
        eth_positions = [item for item in positions if item.symbol == SYMBOL]
        open_orders = await self.adapter.fetch_open_orders(ACCOUNT_ID, SYMBOL)
        open_algo_orders = await self.adapter.fetch_open_algo_orders(SYMBOL)
        return {
            "usdt_wallet_balance": None if usdt_balance is None else format(usdt_balance.wallet_balance, "f"),
            "usdt_available_balance": None if usdt_balance is None else format(usdt_balance.available_balance, "f"),
            "eth_position_count": len(eth_positions),
            "open_order_count": len(open_orders),
            "open_algo_order_count": len(open_algo_orders),
        }

    async def limit_modify_cancel(self) -> dict[str, object]:
        entry_price = self._price_below_market(Decimal("0.70"))
        modified_price = self._price_below_market(Decimal("0.69"))
        limit_quantity = self._minimum_quantity_for_price(entry_price)
        request = OrderRequest(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            side=Side.BUY,
            order_type=OrderType.LIMIT,
            quantity=limit_quantity,
            price=entry_price,
            time_in_force=TimeInForce.GTC,
            position_side=PositionSide.LONG if self.hedge_mode else PositionSide.BOTH,
            client_order_id=self._next_id("limit"),
        )
        receipt = await self.adapter.submit_order(request)
        client_order_id = request.client_order_id
        current = await self.adapter.fetch_order(symbol=SYMBOL, client_order_id=client_order_id)
        replace = ReplaceIntent(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            client_order_id=client_order_id,
            new_price=modified_price,
        )
        replace_receipt = await self.adapter.replace_order(replace)
        replaced = await self.adapter.fetch_order(symbol=SYMBOL, client_order_id=client_order_id)
        cancel = CancelIntent(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            client_order_id=client_order_id,
        )
        cancel_receipt = await self.adapter.cancel_order(cancel)
        return {
            "client_order_id": client_order_id,
            "quantity": format(limit_quantity, "f"),
            "submitted": receipt.accepted,
            "initial_price": format(current.price or entry_price, "f"),
            "replaced": replace_receipt.accepted,
            "modified_price": format(replaced.price or modified_price, "f"),
            "canceled": cancel_receipt.accepted,
        }

    async def market_entry_and_close(self) -> dict[str, object]:
        request = OrderRequest(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            side=Side.BUY,
            order_type=OrderType.MARKET,
            quantity=self.market_quantity,
            position_side=PositionSide.LONG if self.hedge_mode else PositionSide.BOTH,
            reduce_only=False,
            client_order_id=self._next_id("market"),
        )
        receipt = await self.adapter.submit_order(request)
        await asyncio.sleep(0.5)
        close_details = await self.cleanup()
        return {
            "client_order_id": request.client_order_id,
            "quantity": format(self.market_quantity, "f"),
            "accepted": receipt.accepted,
            "close_actions": close_details["flattened"],
        }

    async def stop_loss_take_profit_cancel(self) -> dict[str, object]:
        entry = await self._open_small_long()
        protection = await self._place_protection_orders()
        await self._cancel_orders_by_client_ids(protection["client_order_ids"])
        close_details = await self.cleanup()
        return {
            "entry": entry,
            "protection": protection,
            "close_actions": close_details["flattened"],
        }

    async def update_stop_loss_take_profit(self) -> dict[str, object]:
        entry = await self._open_small_long()
        first = await self._place_protection_orders()
        await self._cancel_orders_by_client_ids(first["client_order_ids"])
        second = await self._place_protection_orders(
            stop_factor=Decimal("0.88"),
            take_profit_factor=Decimal("1.12"),
            label="protection-update",
        )
        await self._cancel_orders_by_client_ids(second["client_order_ids"])
        close_details = await self.cleanup()
        return {
            "entry": entry,
            "initial_protection": first,
            "updated_protection": second,
            "close_actions": close_details["flattened"],
        }

    async def emulated_bracket(self) -> dict[str, object]:
        entry = await self._open_small_long(label="bracket-entry")
        protection = await self._place_protection_orders(label="bracket")
        open_orders = await self.adapter.fetch_open_orders(ACCOUNT_ID, SYMBOL)
        await self._cancel_orders_by_client_ids(protection["client_order_ids"])
        close_details = await self.cleanup()
        return {
            "entry": entry,
            "protection": protection,
            "open_order_count_after_attach": len(open_orders),
            "close_actions": close_details["flattened"],
            "note": "Binance USD-M does not expose a native bracket order here; this test exercises the emulated entry-then-protection flow.",
        }

    async def _open_small_long(self, *, label: str = "entry") -> dict[str, object]:
        request = OrderRequest(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            side=Side.BUY,
            order_type=OrderType.MARKET,
            quantity=self.market_quantity,
            position_side=PositionSide.LONG if self.hedge_mode else PositionSide.BOTH,
            reduce_only=False,
            client_order_id=self._next_id(label),
        )
        receipt = await self.adapter.submit_order(request)
        await asyncio.sleep(0.5)
        positions = await self.adapter.fetch_positions(ACCOUNT_ID)
        relevant = [item for item in positions if item.symbol == SYMBOL and item.quantity != 0]
        return {
            "client_order_id": request.client_order_id,
            "accepted": receipt.accepted,
            "quantity": format(self.market_quantity, "f"),
            "positions_after_entry": [
                {
                    "position_side": item.position_side.value,
                    "quantity": format(item.quantity, "f"),
                    "entry_price": None if item.entry_price is None else format(item.entry_price, "f"),
                }
                for item in relevant
            ],
        }

    async def _place_protection_orders(
        self,
        *,
        stop_factor: Decimal = Decimal("0.90"),
        take_profit_factor: Decimal = Decimal("1.10"),
        label: str = "protection",
    ) -> dict[str, object]:
        stop_price = self._price_below_market(stop_factor)
        take_profit_price = self._price_above_market(take_profit_factor)
        stop_id = self._next_id(f"{label}-sl")
        tp_id = self._next_id(f"{label}-tp")

        stop_request = OrderRequest(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            side=Side.SELL,
            order_type=OrderType.STOP_MARKET,
            quantity=self.market_quantity,
            stop_price=stop_price,
            position_side=PositionSide.LONG if self.hedge_mode else PositionSide.BOTH,
            reduce_only=not self.hedge_mode,
            client_order_id=stop_id,
            metadata={"workingType": "MARK_PRICE"},
        )
        tp_request = OrderRequest(
            account_id=ACCOUNT_ID,
            venue=self.adapter.venue,
            symbol=SYMBOL,
            side=Side.SELL,
            order_type=OrderType.TAKE_PROFIT_MARKET,
            quantity=self.market_quantity,
            stop_price=take_profit_price,
            position_side=PositionSide.LONG if self.hedge_mode else PositionSide.BOTH,
            reduce_only=not self.hedge_mode,
            client_order_id=tp_id,
            metadata={"workingType": "MARK_PRICE"},
        )

        stop_receipt = await self.adapter.submit_order(stop_request)
        tp_receipt = await self.adapter.submit_order(tp_request)
        await asyncio.sleep(0.5)
        open_orders = await self.adapter.fetch_open_algo_orders(SYMBOL)
        return {
            "stop_price": format(stop_price, "f"),
            "take_profit_price": format(take_profit_price, "f"),
            "stop_client_order_id": stop_id,
            "take_profit_client_order_id": tp_id,
            "stop_accepted": stop_receipt.accepted,
            "take_profit_accepted": tp_receipt.accepted,
            "client_order_ids": [stop_id, tp_id],
            "open_orders_after_submit": [
                {
                    "client_order_id": item.reference.client_order_id,
                    "type": item.order_type.value,
                    "status": item.status.value,
                    "stop_price": None if item.stop_price is None else format(item.stop_price, "f"),
                }
                for item in open_orders
                if item.reference.client_order_id in {stop_id, tp_id}
            ],
        }

    async def _cancel_orders_by_client_ids(self, client_order_ids: list[str]) -> None:
        for client_order_id in client_order_ids:
            await self.adapter.cancel_algo_order(client_algo_id=client_order_id)

    def _next_id(self, label: str) -> str:
        self._sequence += 1
        stamp = datetime.now(timezone.utc).strftime("%m%d%H%M%S")
        safe_label = "".join(ch for ch in label.upper() if ch.isalnum())[:8]
        return f"QB{stamp}{self._sequence:03d}{safe_label}"[:35]

    def _price_below_market(self, factor: Decimal) -> Decimal:
        return quantize_to_step(self.mark_price * factor, self.tick_size)

    def _price_above_market(self, factor: Decimal) -> Decimal:
        return quantize_to_step(self.mark_price * factor, self.tick_size)

    def _minimum_quantity_for_price(self, price: Decimal) -> Decimal:
        required = (self.min_notional / price).quantize(Decimal("0.00000001"), rounding=ROUND_UP)
        steps = (required / self.step_size).to_integral_value(rounding=ROUND_UP)
        quantity = steps * self.step_size
        return quantity if quantity >= self.step_size else self.step_size


async def _run_case(name: str, action: Callable[[], Awaitable[dict[str, object]]]) -> CaseResult:
    try:
        details = await action()
        return CaseResult(name=name, passed=True, details=details)
    except Exception as exc:
        return CaseResult(
            name=name,
            passed=False,
            error=f"{type(exc).__name__}: {exc}",
            details={"traceback": traceback.format_exc(limit=3)},
        )


async def main() -> int:
    report = LiveReport(started_at=datetime.now(timezone.utc).isoformat())
    harness = BinanceLiveHarness()

    try:
        preflight = await harness.prepare()
        report.hedge_mode = bool(preflight["hedge_mode"])
        report.mark_price = str(preflight["mark_price"])
        report.quantity = str(preflight["market_quantity"])
        report.leverage = harness.target_leverage
        report.add(CaseResult(name="prepare", passed=True, details=preflight))

        for name, action in (
            ("preflight_reads", harness.preflight_reads),
            ("limit_modify_cancel", harness.limit_modify_cancel),
            ("market_entry_and_close", harness.market_entry_and_close),
            ("stop_loss_take_profit_cancel", harness.stop_loss_take_profit_cancel),
            ("update_stop_loss_take_profit", harness.update_stop_loss_take_profit),
            ("emulated_bracket", harness.emulated_bracket),
        ):
            report.add(await _run_case(name, action))
            cleanup_result = await harness.cleanup()
            report.add(CaseResult(name=f"{name}_post_cleanup", passed=True, details=cleanup_result))
    except Exception as exc:
        report.add(
            CaseResult(
                name="fatal",
                passed=False,
                error=f"{type(exc).__name__}: {exc}",
                details={"traceback": traceback.format_exc(limit=5)},
            )
        )
    finally:
        try:
            await harness.shutdown()
        except Exception as exc:
            report.add(
                CaseResult(
                    name="shutdown_cleanup",
                    passed=False,
                    error=f"{type(exc).__name__}: {exc}",
                    details={"traceback": traceback.format_exc(limit=3)},
                )
            )
        report.finished_at = datetime.now(timezone.utc).isoformat()
        REPORT_PATH.write_text(json.dumps(asdict(report), indent=2), encoding="utf-8")
        print(json.dumps(asdict(report), indent=2))

    return 0 if all(case.passed for case in report.cases) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
