from __future__ import annotations

from typing import TypeAlias

from pydantic import Field

from qbridge.core.enums import EventType
from qbridge.core.ids import new_prefixed_id
from qbridge.core.invariants import NonEmptyText, UtcDateTime
from qbridge.core.time import utc_now
from qbridge.core.versioning import SchemaTaggedModel, schema_id
from qbridge.contracts.balances import BalanceSnapshot
from qbridge.contracts.fills import Fill
from qbridge.contracts.orders import OrderReject, OrderState, SubmissionReceipt
from qbridge.contracts.positions import PositionSnapshot
from qbridge.contracts.reconciliation import ReconciliationReport


class BridgeEvent(SchemaTaggedModel):
    schema_version: str = Field(default=schema_id("bridge_event", 1))
    event_id: NonEmptyText = Field(default_factory=lambda: new_prefixed_id("evt"))
    event_type: EventType
    venue: NonEmptyText
    account_id: NonEmptyText | None = None
    intent_id: NonEmptyText | None = None
    order_id: NonEmptyText | None = None
    occurred_at: UtcDateTime = Field(default_factory=utc_now)


class OrderSubmitted(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_submitted", 1))
    event_type: EventType = EventType.ORDER_SUBMITTED
    receipt: SubmissionReceipt


class OrderAccepted(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_accepted", 1))
    event_type: EventType = EventType.ORDER_ACCEPTED
    order: OrderState


class OrderRejected(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_rejected", 1))
    event_type: EventType = EventType.ORDER_REJECTED
    rejection: OrderReject


class OrderPartiallyFilled(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_partially_filled", 1))
    event_type: EventType = EventType.ORDER_PARTIALLY_FILLED
    order: OrderState
    fill: Fill


class OrderFilled(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_filled", 1))
    event_type: EventType = EventType.ORDER_FILLED
    order: OrderState
    fill: Fill


class OrderCanceled(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_canceled", 1))
    event_type: EventType = EventType.ORDER_CANCELED
    order: OrderState


class OrderExpired(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_expired", 1))
    event_type: EventType = EventType.ORDER_EXPIRED
    order: OrderState


class OrderReplaced(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_order_replaced", 1))
    event_type: EventType = EventType.ORDER_REPLACED
    old_order: OrderState
    new_order: OrderState


class PositionUpdated(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_position_updated", 1))
    event_type: EventType = EventType.POSITION_UPDATED
    position: PositionSnapshot


class BalanceUpdated(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_balance_updated", 1))
    event_type: EventType = EventType.BALANCE_UPDATED
    balance: BalanceSnapshot


class BrokerDisconnected(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_broker_disconnected", 1))
    event_type: EventType = EventType.BROKER_DISCONNECTED
    reason: NonEmptyText | None = None


class BrokerReconnected(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_broker_reconnected", 1))
    event_type: EventType = EventType.BROKER_RECONNECTED
    details: NonEmptyText | None = None


class ReconciliationCompleted(BridgeEvent):
    schema_version: str = Field(default=schema_id("event_reconciliation_completed", 1))
    event_type: EventType = EventType.RECONCILIATION_COMPLETED
    report: ReconciliationReport


BridgeEventUnion: TypeAlias = (
    OrderSubmitted
    | OrderAccepted
    | OrderRejected
    | OrderPartiallyFilled
    | OrderFilled
    | OrderCanceled
    | OrderExpired
    | OrderReplaced
    | PositionUpdated
    | BalanceUpdated
    | BrokerDisconnected
    | BrokerReconnected
    | ReconciliationCompleted
)
