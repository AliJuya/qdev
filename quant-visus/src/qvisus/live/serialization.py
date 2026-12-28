from __future__ import annotations

from decimal import Decimal
from typing import Any

from qvisus.contracts.live import VisualState
from qvisus.core.time import to_iso, utc_now
from qvisus.security.safe_display import safe_account_id
from qvisus.state.live_state import VisualStateStore
from qvisus.utils.formatting import format_decimal


def _coerce_snapshot(state: VisualStateStore | VisualState) -> VisualState:
    if isinstance(state, VisualStateStore):
        return state.snapshot()
    return state


def _safe_float(value: Decimal | None) -> float:
    if value is None:
        return 0.0
    return float(value)


def serialize_live_state(
    state: VisualStateStore | VisualState,
    *,
    profile_id: str,
    error: str | None = None,
) -> dict[str, Any]:
    snapshot = _coerce_snapshot(state)
    portfolio = snapshot.portfolio
    broker_profile = snapshot.broker_profile
    broker_health = snapshot.broker_health
    positions = tuple(sorted(snapshot.positions, key=lambda item: abs(item.notional), reverse=True))
    total_abs_notional = sum((abs(item.notional) for item in positions), start=Decimal("0"))
    exposures = []
    rows = []
    for position in positions:
        share = float((abs(position.notional) / total_abs_notional) * Decimal("100")) if total_abs_notional > 0 else 0.0
        exposures.append(
            {
                "symbol": position.symbol,
                "side": position.side,
                "notional": format_decimal(position.notional),
                "share_pct": round(share, 2),
                "unrealized_pnl": format_decimal(position.unrealized_pnl),
            }
        )
        rows.append(
            {
                "symbol": position.symbol,
                "side": position.side,
                "quantity": format_decimal(position.quantity, places=6),
                "entry_price": format_decimal(position.entry_price),
                "mark_price": format_decimal(position.mark_price),
                "notional": format_decimal(position.notional),
                "unrealized_pnl": format_decimal(position.unrealized_pnl),
                "realized_pnl": format_decimal(position.realized_pnl),
                "liquidation_price": format_decimal(position.liquidation_price),
                "leverage": format_decimal(position.leverage, places=2),
                "strategy_id": position.strategy_id or "-",
                "signal_id": position.signal_id or "-",
                "stop_loss": format_decimal(position.stop_loss),
                "take_profit": format_decimal(position.take_profit),
                "exposure_share_pct": round(share, 2),
                "pnl_positive": _safe_float(position.unrealized_pnl) >= 0,
            }
        )

    connected = broker_health.connected if broker_health is not None else (broker_profile.connected if broker_profile is not None else error is None)
    last_update = snapshot.last_event_ts or (portfolio.ts if portfolio is not None else utc_now())
    venue = portfolio.venue if portfolio is not None else (broker_profile.venue if broker_profile is not None else "-")
    account_id = portfolio.account_id if portfolio is not None else (broker_profile.account_id if broker_profile is not None else "-")
    return {
        "generated_at": to_iso(utc_now()),
        "error": error,
        "profile": {
            "profile_id": broker_profile.profile_id if broker_profile is not None else profile_id,
            "venue": venue,
            "account_id": safe_account_id(account_id),
            "account_type": broker_profile.account_type if broker_profile is not None else "-",
            "connected": connected,
            "last_heartbeat_ts": None if broker_profile is None or broker_profile.last_heartbeat_ts is None else to_iso(broker_profile.last_heartbeat_ts),
            "capabilities": dict(broker_profile.capabilities) if broker_profile is not None else {},
        },
        "health": {
            "connected": connected,
            "event_stream_lag_ms": None if broker_health is None else broker_health.event_stream_lag_ms,
            "last_reconciliation_ts": None if broker_health is None or broker_health.last_reconciliation_ts is None else to_iso(broker_health.last_reconciliation_ts),
            "warnings": [] if broker_health is None else list(broker_health.warnings),
        },
        "summary": {
            "equity": "-" if portfolio is None else format_decimal(portfolio.equity),
            "cash": "-" if portfolio is None else format_decimal(portfolio.cash),
            "available_balance": "-" if portfolio is None else format_decimal(portfolio.available_balance),
            "margin_used": "-" if portfolio is None else format_decimal(portfolio.margin_used),
            "unrealized_pnl": "-" if portfolio is None else format_decimal(portfolio.unrealized_pnl),
            "realized_pnl": "-" if portfolio is None else format_decimal(portfolio.realized_pnl),
            "open_positions": len(positions) if portfolio is None else portfolio.open_position_count,
            "open_orders": len(snapshot.orders) if portfolio is None else portfolio.open_order_count,
            "last_update_ts": to_iso(last_update),
        },
        "positions": rows,
        "exposures": exposures,
    }

