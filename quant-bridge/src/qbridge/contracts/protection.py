from __future__ import annotations

from pydantic import Field, model_validator

from qbridge.core.enums import OrderType, PositionSide
from qbridge.core.invariants import NonEmptyText, PositiveDecimal, UpperSymbol
from qbridge.core.versioning import SchemaTaggedModel, schema_id


class StopLossLeg(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("stop_loss_leg", 1))
    order_type: OrderType = OrderType.STOP_MARKET
    trigger_price: PositiveDecimal
    limit_price: PositiveDecimal | None = None
    reduce_only: bool = True


class TakeProfitLeg(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("take_profit_leg", 1))
    order_type: OrderType = OrderType.TAKE_PROFIT_MARKET
    trigger_price: PositiveDecimal
    limit_price: PositiveDecimal | None = None
    reduce_only: bool = True


class TrailingStopLeg(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("trailing_stop_leg", 1))
    callback_rate: PositiveDecimal
    activation_price: PositiveDecimal | None = None
    reduce_only: bool = True


class ProtectionGroup(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("protection_group", 1))
    stop_loss: StopLossLeg | None = None
    take_profit: TakeProfitLeg | None = None
    trailing_stop: TrailingStopLeg | None = None
    cancel_remaining_on_trigger: bool = True

    @model_validator(mode="after")
    def _require_leg(self) -> "ProtectionGroup":
        if self.stop_loss is None and self.take_profit is None and self.trailing_stop is None:
            raise ValueError("protection group must define at least one protection leg")
        return self


class ProtectionTarget(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("protection_target", 1))
    venue: NonEmptyText
    account_id: NonEmptyText
    symbol: UpperSymbol
    position_side: PositionSide
    quantity: PositiveDecimal


class ProtectionSubmissionReceipt(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("protection_submission_receipt", 1))
    target: ProtectionTarget
    stop_loss_client_order_id: NonEmptyText | None = None
    take_profit_client_order_id: NonEmptyText | None = None
    trailing_stop_client_order_id: NonEmptyText | None = None
    canceled_client_order_ids: tuple[str, ...] = ()
