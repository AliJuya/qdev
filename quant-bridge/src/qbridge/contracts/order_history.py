from __future__ import annotations

from typing import Any

from pydantic import Field

from qbridge.contracts.orders import OrderReference
from qbridge.core.enums import OrderStatus, OrderTransport, OrderType, PositionSide, Side, TimeInForce
from qbridge.core.invariants import NonEmptyText, NonNegativeDecimal, PositiveDecimal, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class OrderHistoryEntry(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("order_history_entry", 1))
    reference: OrderReference
    account_id: NonEmptyText
    side: Side
    order_type: OrderType
    position_side: PositionSide = PositionSide.BOTH
    status: OrderStatus
    quantity: PositiveDecimal
    executed_quantity: NonNegativeDecimal | None = None
    remaining_quantity: NonNegativeDecimal | None = None
    avg_price: PositiveDecimal | None = None
    price: PositiveDecimal | None = None
    stop_price: PositiveDecimal | None = None
    time_in_force: TimeInForce | None = None
    reduce_only: bool = False
    post_only: bool = False
    close_position: bool | None = None
    transport: OrderTransport = OrderTransport.STANDARD
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: UtcDateTime = Field(default_factory=utc_now)
    updated_at: UtcDateTime = Field(default_factory=utc_now)
