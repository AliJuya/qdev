from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import PositionSide, Side
from qbridge.core.invariants import ExactDecimal, NonEmptyText, PositiveDecimal, UtcDateTime, UpperSymbol
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class PositionHistoryEntry(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("position_history_entry", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    symbol: UpperSymbol
    position_side: PositionSide = PositionSide.BOTH
    side: Side
    quantity_delta: ExactDecimal
    execution_price: PositiveDecimal
    quote_quantity: ExactDecimal
    realized_pnl: ExactDecimal | None = None
    fee_amount: ExactDecimal | None = None
    fee_asset: NonEmptyText | None = None
    order_id: NonEmptyText
    trade_id: NonEmptyText
    source: NonEmptyText = "trade_history"
    occurred_at: UtcDateTime = Field(default_factory=utc_now)
