from __future__ import annotations

from typing import Any

from pydantic import Field, model_validator

from qbridge.core.context import ExecutionContext
from qbridge.core.enums import IntentType, OrderType, PositionSide, Side, TimeInForce
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, PositiveDecimal, UpperSymbol, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id
from qbridge.contracts.protection import ProtectionGroup


class ExecutionIntent(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("execution_intent", 1))
    intent_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("intent"))
    intent_type: IntentType
    account_id: NonEmptyText
    venue: NonEmptyText
    strategy_id: NonEmptyText | None = None
    signal_id: NonEmptyText | None = None
    created_at: UtcDateTime = Field(default_factory=utc_now)
    context: ExecutionContext = Field(default_factory=ExecutionContext)
    metadata: dict[str, Any] = Field(default_factory=dict)


class OrderIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("order_intent", 1))
    intent_type: IntentType = IntentType.ORDER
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

    @model_validator(mode="after")
    def _validate_shape(self) -> "OrderIntent":
        if self.order_type == OrderType.MARKET and self.price is not None:
            raise ValueError("market orders must not define a price")
        if self.order_type == OrderType.LIMIT and self.price is None:
            raise ValueError("limit orders must define a price")
        if self.order_type in {OrderType.STOP_MARKET, OrderType.TAKE_PROFIT_MARKET} and self.stop_price is None:
            raise ValueError("conditional market orders must define stop_price")
        if self.order_type in {OrderType.STOP, OrderType.TAKE_PROFIT}:
            if self.stop_price is None or self.price is None:
                raise ValueError("conditional limit orders must define price and stop_price")
        if self.post_only and self.order_type != OrderType.LIMIT:
            raise ValueError("post_only is only valid for limit orders")
        if self.order_type == OrderType.LIMIT and self.time_in_force is None:
            raise ValueError("limit orders must define time_in_force")
        return self


class BracketIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("bracket_intent", 1))
    intent_type: IntentType = IntentType.BRACKET
    entry: OrderIntent
    protection: ProtectionGroup


class CancelIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("cancel_intent", 1))
    intent_type: IntentType = IntentType.CANCEL
    symbol: UpperSymbol
    client_order_id: NonEmptyText | None = None
    venue_order_id: NonEmptyText | None = None

    @model_validator(mode="after")
    def _require_target(self) -> "CancelIntent":
        if self.client_order_id is None and self.venue_order_id is None:
            raise ValueError("cancel intent must define client_order_id or venue_order_id")
        return self


class ReplaceIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("replace_intent", 1))
    intent_type: IntentType = IntentType.REPLACE
    symbol: UpperSymbol
    client_order_id: NonEmptyText | None = None
    venue_order_id: NonEmptyText | None = None
    new_price: PositiveDecimal | None = None
    new_quantity: PositiveDecimal | None = None

    @model_validator(mode="after")
    def _require_target_and_change(self) -> "ReplaceIntent":
        if self.client_order_id is None and self.venue_order_id is None:
            raise ValueError("replace intent must define client_order_id or venue_order_id")
        if self.new_price is None and self.new_quantity is None:
            raise ValueError("replace intent must define a new price or quantity")
        return self


class ClosePositionIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("close_position_intent", 1))
    intent_type: IntentType = IntentType.CLOSE_POSITION
    symbol: UpperSymbol
    position_side: PositionSide = PositionSide.BOTH
    quantity: PositiveDecimal | None = None
    reduce_only: bool = True


class UpdateProtectionIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("update_protection_intent", 1))
    intent_type: IntentType = IntentType.UPDATE_PROTECTION
    symbol: UpperSymbol
    position_side: PositionSide = PositionSide.BOTH
    quantity: PositiveDecimal | None = None
    protection: ProtectionGroup
    existing_client_order_ids: tuple[str, ...] = ()


class ScaleInIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("scale_in_intent", 1))
    intent_type: IntentType = IntentType.SCALE_IN
    order: OrderIntent


class ScaleOutIntent(ExecutionIntent):
    schema_version: str = Field(default=schema_id("scale_out_intent", 1))
    intent_type: IntentType = IntentType.SCALE_OUT
    order: OrderIntent
