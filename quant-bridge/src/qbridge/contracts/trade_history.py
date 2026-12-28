from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import LiquidityIndicator, PositionSide, Side
from qbridge.core.invariants import ExactDecimal, NonEmptyText, PositiveDecimal, UtcDateTime, UpperSymbol
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class TradeHistoryEntry(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("trade_history_entry", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    symbol: UpperSymbol
    trade_id: NonEmptyText
    order_id: NonEmptyText
    side: Side
    position_side: PositionSide = PositionSide.BOTH
    quantity: PositiveDecimal
    price: PositiveDecimal
    quote_quantity: ExactDecimal
    realized_pnl: ExactDecimal | None = None
    fee_amount: ExactDecimal | None = None
    fee_asset: NonEmptyText | None = None
    liquidity: LiquidityIndicator = LiquidityIndicator.UNKNOWN
    occurred_at: UtcDateTime = Field(default_factory=utc_now)
