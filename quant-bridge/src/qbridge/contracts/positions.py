from __future__ import annotations

from pydantic import Field

from qbridge.core.enums import MarginMode, PositionSide
from qbridge.core.invariants import ExactDecimal, NonEmptyText, PositiveDecimal, UpperSymbol, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class PositionSnapshot(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("position_snapshot", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    symbol: UpperSymbol
    position_side: PositionSide = PositionSide.BOTH
    quantity: ExactDecimal
    entry_price: PositiveDecimal | None = None
    break_even_price: PositiveDecimal | None = None
    mark_price: PositiveDecimal | None = None
    unrealized_pnl: ExactDecimal | None = None
    realized_pnl: ExactDecimal | None = None
    margin_mode: MarginMode = MarginMode.UNKNOWN
    updated_at: UtcDateTime = Field(default_factory=utc_now)
