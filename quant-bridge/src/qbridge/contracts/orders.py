from __future__ import annotations

from typing import Any

from pydantic import Field

from qbridge.core.enums import OrderStatus, OrderType, PositionSide, Side, TimeInForce
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, NonNegativeDecimal, PositiveDecimal, UpperSymbol, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class OrderReference(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("order_reference", 1))
    order_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("ord"))
    client_order_id: NonEmptyText | None = None
    venue_order_id: NonEmptyText | None = None
    venue: NonEmptyText
    symbol: UpperSymbol


class OrderRequest(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("order_request", 1))
    account_id: NonEmptyText
    venue: NonEmptyText
    symbol: UpperSymbol
    side: Side
    order_type: OrderType
    quantity: PositiveDecimal
    price: PositiveDecimal | None = None
    stop_price: PositiveDecimal | None = None
    time_in_force: TimeInForce | None = None
    position_side: PositionSide = PositionSide.BOTH
    reduce_only: bool = False
    post_only: bool = False
    client_order_id: NonEmptyText | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class OrderAck(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("order_ack", 1))
    reference: OrderReference
    status: OrderStatus = OrderStatus.SUBMITTED
    accepted_at: UtcDateTime = Field(default_factory=utc_now)
    message: NonEmptyText | None = None


class OrderReject(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("order_reject", 1))
    reference: OrderReference
    rejected_at: UtcDateTime = Field(default_factory=utc_now)
    reason: NonEmptyText
    code: NonEmptyText | None = None


class OrderState(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("order_state", 1))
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
    updated_at: UtcDateTime = Field(default_factory=utc_now)


class SubmissionReceipt(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("submission_receipt", 1))
    intent_id: NonEmptyText
    plan_id: NonEmptyText | None = None
    accepted: bool
    primary_order: OrderAck | None = None
    rejection: OrderReject | None = None
    message: NonEmptyText | None = None
