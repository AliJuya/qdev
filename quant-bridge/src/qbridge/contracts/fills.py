from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import LiquidityIndicator, Side
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, PositiveDecimal, UpperSymbol, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class Fill(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("fill", 1))
    fill_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("fill"))
    order_id: NonEmptyText
    client_order_id: NonEmptyText | None = None
    venue_order_id: NonEmptyText | None = None
    trade_id: NonEmptyText | None = None
    venue: NonEmptyText
    symbol: UpperSymbol
    side: Side
    quantity: PositiveDecimal
    price: PositiveDecimal
    fee_amount: PositiveDecimal | None = None
    fee_asset: NonEmptyText | None = None
    liquidity: LiquidityIndicator = LiquidityIndicator.UNKNOWN
    occurred_at: UtcDateTime = Field(default_factory=utc_now)
