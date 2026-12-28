from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any, Iterable, Mapping

from qvisus.contracts.broker_profiles import BrokerHealthSnapshot, BrokerProfileSnapshot
from qvisus.contracts.fills import FillSnapshot
from qvisus.contracts.orders import OrderSnapshot
from qvisus.contracts.portfolio import PortfolioSnapshot
from qvisus.contracts.positions import PositionSnapshot
from qvisus.core.errors import AdapterError
from qvisus.core.time import parse_datetime
from qvisus.core.time import utc_now
from qvisus.utils.numeric import to_decimal


def _read(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


class QuantBridgeAdapter:
    """Map QuantBridge-normalized outputs into QuantVisus display contracts."""

    def map_profile(self, profile: Mapping[str, Any] | Any) -> BrokerProfileSnapshot:
        return BrokerProfileSnapshot(
            profile_id=str(_read(profile, "profile_id", _read(profile, "account_id", "profile"))),
            venue=str(_read(profile, "venue", "unknown")),
            account_id=str(_read(profile, "account_id", "unknown")),
            account_type=str(_read(profile, "account_type", "trading")),
            connected=bool(_read(profile, "connected", True)),
            last_heartbeat_ts=self._datetime_or_none(_read(profile, "last_heartbeat_ts")),
            permissions=tuple(_read(profile, "permissions", ()) or ()),
            capabilities=dict(_read(profile, "capabilities", {}) or {}),
            metadata=dict(_read(profile, "metadata", {}) or {}),
        )

    def map_health(self, health: Mapping[str, Any] | Any) -> BrokerHealthSnapshot:
        return BrokerHealthSnapshot(
            profile_id=str(_read(health, "profile_id", "profile")),
            connected=bool(_read(health, "connected", True)),
            event_stream_lag_ms=None if _read(health, "event_stream_lag_ms") is None else int(_read(health, "event_stream_lag_ms")),
            last_reconciliation_ts=self._datetime_or_none(_read(health, "last_reconciliation_ts")),
            rate_limit_usage=dict(_read(health, "rate_limit_usage", {}) or {}),
            warnings=tuple(_read(health, "warnings", ()) or ()),
            metadata=dict(_read(health, "metadata", {}) or {}),
        )

    def map_portfolio(
        self,
        account_state: Mapping[str, Any] | Any,
        *,
        profile_id: str,
        open_orders: Iterable[Mapping[str, Any] | Any] = (),
        realized_pnl: Decimal | None = None,
        exposures_by_strategy: Mapping[str, Decimal] | None = None,
    ) -> PortfolioSnapshot:
        positions = tuple(_read(account_state, "positions", ()) or ())
        symbol_exposure: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        open_position_count = 0
        for position in positions:
            quantity = to_decimal(_read(position, "quantity"), default=Decimal("0")) or Decimal("0")
            if quantity == 0:
                continue
            open_position_count += 1
            symbol = str(_read(position, "symbol", "UNKNOWN")).upper()
            notional = to_decimal(_read(position, "notional"))
            if notional is None:
                notional = abs(quantity) * (to_decimal(_read(position, "mark_price"), default=Decimal("0")) or Decimal("0"))
            symbol_exposure[symbol] += notional

        venue = str(_read(account_state, "venue", "unknown"))
        account_id = str(_read(account_state, "account_id", "unknown"))
        total_wallet_balance = to_decimal(_read(account_state, "total_wallet_balance"), default=Decimal("0")) or Decimal("0")
        total_unrealized_profit = to_decimal(_read(account_state, "total_unrealized_profit"), default=Decimal("0")) or Decimal("0")
        margin_balance = to_decimal(_read(account_state, "total_margin_balance"), default=total_wallet_balance) or total_wallet_balance
        return PortfolioSnapshot(
            ts=self._datetime_or_none(_read(account_state, "updated_at")) or utc_now(),
            profile_id=profile_id,
            account_id=account_id,
            venue=venue,
            equity=margin_balance,
            cash=total_wallet_balance,
            available_balance=to_decimal(_read(account_state, "available_balance")),
            margin_used=to_decimal(_read(account_state, "total_initial_margin")),
            unrealized_pnl=total_unrealized_profit,
            realized_pnl=realized_pnl or Decimal("0"),
            open_position_count=open_position_count,
            open_order_count=sum(1 for _ in open_orders),
            exposure_by_symbol=dict(symbol_exposure),
            exposure_by_strategy=dict(exposures_by_strategy or {}),
            metadata=dict(_read(account_state, "metadata", {}) or {}),
        )

    def map_position(self, position: Mapping[str, Any] | Any, *, profile_id: str) -> PositionSnapshot:
        return PositionSnapshot(
            ts=self._datetime_or_none(_read(position, "updated_at")) or utc_now(),
            profile_id=profile_id,
            account_id=str(_read(position, "account_id", "unknown")),
            venue=str(_read(position, "venue", "unknown")),
            symbol=str(_read(position, "symbol", "UNKNOWN")).upper(),
            side=str(_read(position, "position_side", _read(position, "side", "BOTH"))),
            quantity=to_decimal(_read(position, "quantity"), default=Decimal("0")) or Decimal("0"),
            entry_price=to_decimal(_read(position, "entry_price"), default=Decimal("0")) or Decimal("0"),
            mark_price=to_decimal(_read(position, "mark_price"), default=Decimal("0")) or Decimal("0"),
            notional=to_decimal(_read(position, "notional"), default=Decimal("0")) or Decimal("0"),
            unrealized_pnl=to_decimal(_read(position, "unrealized_pnl"), default=Decimal("0")) or Decimal("0"),
            realized_pnl=to_decimal(_read(position, "realized_pnl")),
            liquidation_price=to_decimal(_read(position, "liquidation_price")),
            margin_mode=_read(position, "margin_mode"),
            leverage=to_decimal(_read(position, "leverage")),
            strategy_id=_read(position, "strategy_id"),
            signal_id=_read(position, "signal_id"),
            stop_loss=to_decimal(_read(position, "stop_loss")),
            take_profit=to_decimal(_read(position, "take_profit")),
            metadata=dict(_read(position, "metadata", {}) or {}),
        )

    def map_order(self, order: Mapping[str, Any] | Any, *, profile_id: str) -> OrderSnapshot:
        reference = _read(order, "reference", {})
        order_id = _read(reference, "order_id", _read(order, "order_id"))
        client_order_id = _read(reference, "client_order_id", _read(order, "client_order_id"))
        symbol = _read(reference, "symbol", _read(order, "symbol", "UNKNOWN"))
        venue = _read(reference, "venue", _read(order, "venue", "unknown"))
        if client_order_id is None:
            raise AdapterError("bridge order is missing client_order_id")
        return OrderSnapshot(
            ts=self._datetime_or_none(_read(order, "updated_at")) or utc_now(),
            profile_id=profile_id,
            account_id=str(_read(order, "account_id", "unknown")),
            venue=str(venue),
            symbol=str(symbol).upper(),
            order_id=None if order_id is None else str(order_id),
            client_order_id=str(client_order_id),
            side=str(_read(order, "side", "UNKNOWN")),
            order_type=str(_read(order, "order_type", "UNKNOWN")),
            status=str(_read(order, "status", "UNKNOWN")),
            quantity=to_decimal(_read(order, "quantity"), default=Decimal("0")) or Decimal("0"),
            filled_quantity=to_decimal(_read(order, "executed_quantity"), default=Decimal("0")) or Decimal("0"),
            remaining_quantity=to_decimal(_read(order, "remaining_quantity"), default=Decimal("0")) or Decimal("0"),
            price=to_decimal(_read(order, "price")),
            stop_price=to_decimal(_read(order, "stop_price")),
            avg_fill_price=to_decimal(_read(order, "avg_price")),
            reduce_only=_read(order, "reduce_only"),
            post_only=_read(order, "post_only"),
            time_in_force=None if _read(order, "time_in_force") is None else str(_read(order, "time_in_force")),
            strategy_id=_read(order, "strategy_id"),
            signal_id=_read(order, "signal_id"),
            metadata=dict(_read(order, "metadata", {}) or {}),
        )

    def map_fill(self, fill: Mapping[str, Any] | Any, *, profile_id: str) -> FillSnapshot:
        return FillSnapshot(
            ts=self._datetime_or_none(_read(fill, "occurred_at", _read(fill, "timestamp"))) or utc_now(),
            profile_id=profile_id,
            account_id=str(_read(fill, "account_id", "unknown")),
            venue=str(_read(fill, "venue", "unknown")),
            symbol=str(_read(fill, "symbol", "UNKNOWN")).upper(),
            fill_id=str(_read(fill, "trade_id", _read(fill, "fill_id", "fill"))),
            order_id=None if _read(fill, "order_id") is None else str(_read(fill, "order_id")),
            client_order_id=str(_read(fill, "client_order_id", _read(fill, "order_id", "unknown"))),
            side=str(_read(fill, "side", "UNKNOWN")),
            quantity=to_decimal(_read(fill, "quantity"), default=Decimal("0")) or Decimal("0"),
            price=to_decimal(_read(fill, "price"), default=Decimal("0")) or Decimal("0"),
            fee=to_decimal(_read(fill, "fee_amount", _read(fill, "fee"))),
            fee_asset=_read(fill, "fee_asset"),
            strategy_id=_read(fill, "strategy_id"),
            signal_id=_read(fill, "signal_id"),
            metadata=dict(_read(fill, "metadata", {}) or {}),
        )

    @staticmethod
    def _datetime_or_none(value: Any):
        if value is None:
            return None
        return parse_datetime(value)
