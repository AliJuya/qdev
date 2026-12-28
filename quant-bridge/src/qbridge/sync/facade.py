from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from qbridge.api import QuantBridge
from qbridge.contracts.intents import BracketIntent, OrderIntent, UpdateProtectionIntent
from qbridge.contracts.protection import ProtectionGroup, ProtectionSubmissionReceipt
from qbridge.contracts.workflow import BracketSubmissionReceipt
from qbridge.core.enums import PositionSide, TimeInForce


class SyncQuantBridge:
    """Thin synchronous facade over the async QuantBridge API."""

    def __init__(self, bridge: QuantBridge) -> None:
        self.bridge = bridge

    @classmethod
    def from_profile(cls, profile_name: str, *, root: str | Path = ".") -> "SyncQuantBridge":
        return cls(QuantBridge.from_profile(profile_name, root=root))

    @classmethod
    def from_binance_secrets_file(
        cls,
        *,
        account_id: str,
        path: str | Path,
        venue: str = "binance_usdm",
        base_url: str = "https://fapi.binance.com",
    ) -> "SyncQuantBridge":
        return cls(
            QuantBridge.from_binance_secrets_file(
                account_id=account_id,
                path=path,
                venue=venue,
                base_url=base_url,
            )
        )

    def connect(self) -> None:
        asyncio.run(self.bridge.connect())

    def disconnect(self) -> None:
        asyncio.run(self.bridge.disconnect())

    def buy_market(self, **kwargs: Any):
        return asyncio.run(self.bridge.buy_market(**kwargs))

    def sell_market(self, **kwargs: Any):
        return asyncio.run(self.bridge.sell_market(**kwargs))

    def buy_limit(self, **kwargs: Any):
        return asyncio.run(self.bridge.buy_limit(**kwargs))

    def sell_limit(self, **kwargs: Any):
        return asyncio.run(self.bridge.sell_limit(**kwargs))

    def open_long_market(self, **kwargs: Any):
        return asyncio.run(self.bridge.open_long_market(**kwargs))

    def open_short_market(self, **kwargs: Any):
        return asyncio.run(self.bridge.open_short_market(**kwargs))

    def open_long_limit(self, **kwargs: Any):
        return asyncio.run(self.bridge.open_long_limit(**kwargs))

    def open_short_limit(self, **kwargs: Any):
        return asyncio.run(self.bridge.open_short_limit(**kwargs))

    def submit_order(self, intent: OrderIntent):
        return asyncio.run(self.bridge.submit(intent))

    def submit_bracket(self, *, entry: OrderIntent, protection: ProtectionGroup) -> BracketSubmissionReceipt:
        return asyncio.run(self.bridge.submit_bracket(entry=entry, protection=protection))

    def attach_protection(
        self,
        *,
        symbol: str,
        position_side: PositionSide,
        protection: ProtectionGroup,
        quantity=None,
    ) -> ProtectionSubmissionReceipt:
        return asyncio.run(
            self.bridge.attach_protection(
                symbol=symbol,
                position_side=position_side,
                protection=protection,
                quantity=quantity,
            )
        )

    def update_protection(self, intent: UpdateProtectionIntent) -> ProtectionSubmissionReceipt:
        return asyncio.run(self.bridge.submit(intent))

    def get_positions(self):
        return asyncio.run(self.bridge.get_positions())

    def get_balances(self):
        return asyncio.run(self.bridge.get_balances())

    def get_account_state(self):
        return asyncio.run(self.bridge.get_account_state())

    def get_open_orders(self, *, symbol: str | None = None):
        return asyncio.run(self.bridge.get_open_orders(symbol=symbol))

    def get_order_history(self, *, symbol: str, start_time=None, end_time=None, limit: int = 100, include_protection: bool = True):
        return asyncio.run(
            self.bridge.get_order_history(
                symbol=symbol,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                include_protection=include_protection,
            )
        )

    def get_trade_history(self, *, symbol: str, start_time=None, end_time=None, limit: int = 100, from_id: int | None = None):
        return asyncio.run(
            self.bridge.get_trade_history(
                symbol=symbol,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                from_id=from_id,
            )
        )

    def get_income_history(self, *, symbol: str | None = None, income_type: str | None = None, start_time=None, end_time=None, limit: int = 100, page: int | None = None):
        return asyncio.run(
            self.bridge.get_income_history(
                symbol=symbol,
                income_type=income_type,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                page=page,
            )
        )

    def get_realized_pnl_history(self, *, symbol: str | None = None, start_time=None, end_time=None, limit: int = 100, page: int | None = None):
        return asyncio.run(
            self.bridge.get_realized_pnl_history(
                symbol=symbol,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                page=page,
            )
        )

    def get_position_history(self, *, symbol: str, start_time=None, end_time=None, limit: int = 100, from_id: int | None = None):
        return asyncio.run(
            self.bridge.get_position_history(
                symbol=symbol,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                from_id=from_id,
            )
        )

    def get_position_pnl(self, *, symbol: str | None = None):
        return asyncio.run(self.bridge.get_position_pnl(symbol=symbol))

    def get_open_protection_orders(self, *, symbol: str | None = None):
        return asyncio.run(self.bridge.get_open_protection_orders(symbol))

    def cancel_all_orders(self, *, symbol: str):
        return asyncio.run(self.bridge.cancel_all_orders(symbol=symbol))

    def cancel_all_protection_orders(self, *, symbol: str):
        return asyncio.run(self.bridge.cancel_all_protection_orders(symbol=symbol))

    def set_leverage(self, *, symbol: str, leverage: int):
        return asyncio.run(self.bridge.set_leverage(symbol=symbol, leverage=leverage))
