from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from qbridge.api import QuantBridge


COMMAND_DESCRIPTIONS: dict[str, str] = {
    "commands": "List the available read-only live commands.",
    "summary": "Show a compact live overview for the configured account and one symbol.",
    "account-state": "Fetch the normalized current account snapshot.",
    "balances": "Fetch current balances.",
    "positions": "Fetch current positions.",
    "position-pnl": "Fetch current position PnL snapshots.",
    "open-orders": "Fetch current open standard orders.",
    "open-protection": "Fetch current open protection orders.",
    "order-history": "Fetch merged order history for one symbol.",
    "trade-history": "Fetch trade history for one symbol.",
    "income-history": "Fetch income history, optionally across all symbols.",
    "realized-pnl": "Fetch realized PnL income history.",
    "position-history": "Fetch the normalized position-change history derived from trades.",
    "reconcile": "Run a reconciliation read and show the normalized report.",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only live Binance explorer for QuantBridge.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="summary",
        choices=tuple(COMMAND_DESCRIPTIONS),
        help="Live read command to execute.",
    )
    parser.add_argument("--profile", default="binance_usdm_main", help="Profile name to load from configs/profiles.")
    parser.add_argument("--root", default=".", help="Repository root used for profile loading.")
    parser.add_argument("--account-id", default=None, help="Override account id for read calls when needed.")
    parser.add_argument("--symbol", default="ETHUSDT", help="Symbol for symbol-scoped reads.")
    parser.add_argument("--limit", type=int, default=20, help="Max rows for history commands.")
    parser.add_argument("--start-time", default=None, help="Inclusive start timestamp, ISO-8601.")
    parser.add_argument("--end-time", default=None, help="Inclusive end timestamp, ISO-8601.")
    parser.add_argument("--from-id", type=int, default=None, help="Binance fromId for trade-history and position-history.")
    parser.add_argument("--page", type=int, default=None, help="Page index for Binance income-history.")
    parser.add_argument("--income-type", default=None, help="Optional income type such as REALIZED_PNL or FUNDING_FEE.")
    parser.add_argument("--all-symbols", action="store_true", help="Allow non-symbol-scoped income-history reads.")
    parser.add_argument("--no-protection", action="store_true", help="Exclude protection orders from order-history.")
    return parser


async def run_command(args: argparse.Namespace) -> Any:
    if args.command == "commands":
        return {
            "commands": [{"name": name, "description": description} for name, description in COMMAND_DESCRIPTIONS.items()],
            "examples": [
                "python scripts/live_binance_smoke.py summary",
                "python scripts/live_binance_smoke.py account-state",
                "python scripts/live_binance_smoke.py order-history --symbol ETHUSDT --limit 20",
                "python scripts/live_binance_smoke.py trade-history --symbol ETHUSDT --start-time 2026-05-25T00:00:00Z",
                "python scripts/live_binance_smoke.py income-history --all-symbols --income-type REALIZED_PNL",
            ],
        }

    bridge = QuantBridge.from_profile(args.profile, root=args.root)
    await bridge.connect()
    try:
        account_id = args.account_id
        symbol = args.symbol.upper()

        if args.command == "summary":
            return await _summary(bridge, account_id=account_id, symbol=symbol)
        if args.command == "account-state":
            return await bridge.get_account_state(account_id=account_id)
        if args.command == "balances":
            return await bridge.get_balances(account_id=account_id)
        if args.command == "positions":
            return await bridge.get_positions(account_id=account_id)
        if args.command == "position-pnl":
            return await bridge.get_position_pnl(account_id=account_id, symbol=symbol)
        if args.command == "open-orders":
            return await bridge.get_open_orders(account_id=account_id, symbol=symbol)
        if args.command == "open-protection":
            return await bridge.get_open_protection_orders(symbol=symbol)
        if args.command == "order-history":
            return await bridge.get_order_history(
                symbol=symbol,
                account_id=account_id,
                start_time=args.start_time,
                end_time=args.end_time,
                limit=args.limit,
                include_protection=not args.no_protection,
            )
        if args.command == "trade-history":
            return await bridge.get_trade_history(
                symbol=symbol,
                account_id=account_id,
                start_time=args.start_time,
                end_time=args.end_time,
                limit=args.limit,
                from_id=args.from_id,
            )
        if args.command == "income-history":
            return await bridge.get_income_history(
                account_id=account_id,
                symbol=None if args.all_symbols else symbol,
                income_type=args.income_type,
                start_time=args.start_time,
                end_time=args.end_time,
                limit=args.limit,
                page=args.page,
            )
        if args.command == "realized-pnl":
            return await bridge.get_realized_pnl_history(
                account_id=account_id,
                symbol=None if args.all_symbols else symbol,
                start_time=args.start_time,
                end_time=args.end_time,
                limit=args.limit,
                page=args.page,
            )
        if args.command == "position-history":
            return await bridge.get_position_history(
                symbol=symbol,
                account_id=account_id,
                start_time=args.start_time,
                end_time=args.end_time,
                limit=args.limit,
                from_id=args.from_id,
            )
        if args.command == "reconcile":
            return await bridge.reconcile(account_id=account_id)
        raise ValueError(f"unsupported command: {args.command}")
    finally:
        await bridge.disconnect()


async def _summary(bridge: QuantBridge, *, account_id: str | None, symbol: str) -> dict[str, Any]:
    account_state, balances, positions, open_orders, open_protection_orders, position_pnl = await asyncio.gather(
        bridge.get_account_state(account_id=account_id),
        bridge.get_balances(account_id=account_id),
        bridge.get_positions(account_id=account_id),
        bridge.get_open_orders(account_id=account_id, symbol=symbol),
        bridge.get_open_protection_orders(symbol=symbol),
        bridge.get_position_pnl(account_id=account_id, symbol=symbol),
    )
    symbol_positions = [item for item in positions if item.symbol == symbol and item.quantity != Decimal("0")]
    return {
        "symbol": symbol,
        "account": {
            "account_id": account_state.account_id,
            "venue": account_state.venue,
            "account_mode": account_state.account_mode,
            "total_wallet_balance": account_state.total_wallet_balance,
            "total_margin_balance": account_state.total_margin_balance,
            "total_unrealized_profit": account_state.total_unrealized_profit,
            "available_balance": account_state.available_balance,
        },
        "counts": {
            "balances": len(balances),
            "positions": len(positions),
            "symbol_positions": len(symbol_positions),
            "open_orders": len(open_orders),
            "open_protection_orders": len(open_protection_orders),
            "position_pnl_rows": len(position_pnl),
        },
        "symbol_positions": symbol_positions,
        "open_orders": open_orders,
        "open_protection_orders": open_protection_orders,
        "position_pnl": position_pnl,
    }


def to_jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value


async def async_main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = await run_command(args)
    except Exception as exc:
        error = {
            "command": args.command,
            "error_type": type(exc).__name__,
            "message": str(exc),
        }
        print(json.dumps(error, indent=2), file=sys.stderr)
        return 1

    print(json.dumps(to_jsonable(payload), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(async_main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
