from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from qvisus.contracts.trades import TradeRecord


def test_trade_record_metadata_is_frozen_copy() -> None:
    raw = {"note": "winner"}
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
        metadata=raw,
    )
    raw["note"] = "mutated"
    assert trade.metadata["note"] == "winner"
    with pytest.raises(TypeError):
        trade.metadata["new"] = "x"  # type: ignore[index]

