from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from qvisus.components.trade_markers import trade_overlay
from qvisus.contracts.trades import TradeRecord


def test_trade_overlay_contains_entry_and_exit_markers() -> None:
    trade = TradeRecord(
        trade_id="T-1",
        symbol="BTCUSDT",
        side="LONG",
        quantity=Decimal("1"),
        entry_price=Decimal("100"),
        exit_price=Decimal("105"),
        entry_ts=datetime(2026, 1, 1, tzinfo=UTC),
        exit_ts=datetime(2026, 1, 1, 1, tzinfo=UTC),
        realized_pnl=Decimal("5"),
        fees_paid=Decimal("0.5"),
    )
    overlay = trade_overlay(trade)
    assert overlay.kind == "trade_markers"
    assert [marker.label for marker in overlay.markers] == ["Entry", "Exit"]

