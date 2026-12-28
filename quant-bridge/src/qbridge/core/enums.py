from __future__ import annotations

from enum import StrEnum


class AccountMode(StrEnum):
    ONE_WAY = "one_way"
    HEDGE = "hedge"


class ConnectionStatus(StrEnum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DEGRADED = "degraded"
    RECONNECTING = "reconnecting"


class EventType(StrEnum):
    ORDER_SUBMITTED = "order_submitted"
    ORDER_ACCEPTED = "order_accepted"
    ORDER_REJECTED = "order_rejected"
    ORDER_PARTIALLY_FILLED = "order_partially_filled"
    ORDER_FILLED = "order_filled"
    ORDER_CANCELED = "order_canceled"
    ORDER_EXPIRED = "order_expired"
    ORDER_REPLACED = "order_replaced"
    POSITION_UPDATED = "position_updated"
    BALANCE_UPDATED = "balance_updated"
    BROKER_DISCONNECTED = "broker_disconnected"
    BROKER_RECONNECTED = "broker_reconnected"
    RECONCILIATION_COMPLETED = "reconciliation_completed"


class ExecutionPlanStatus(StrEnum):
    DRAFT = "draft"
    VALIDATED = "validated"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class ExecutionStepType(StrEnum):
    VALIDATE_INTENT = "validate_intent"
    RESOLVE_INSTRUMENT = "resolve_instrument"
    CHECK_CAPABILITIES = "check_capabilities"
    SUBMIT_ORDER = "submit_order"
    SUBMIT_PROTECTION = "submit_protection"
    CANCEL_ORDER = "cancel_order"
    REPLACE_ORDER = "replace_order"
    CLOSE_POSITION = "close_position"
    WAIT_FOR_FILL = "wait_for_fill"
    WAIT_FOR_CANCEL = "wait_for_cancel"
    RECONCILE = "reconcile"
    EMIT_EVENT = "emit_event"


class IntentType(StrEnum):
    ORDER = "order"
    BRACKET = "bracket"
    CANCEL = "cancel"
    REPLACE = "replace"
    CLOSE_POSITION = "close_position"
    UPDATE_PROTECTION = "update_protection"
    SCALE_IN = "scale_in"
    SCALE_OUT = "scale_out"


class LiquidityIndicator(StrEnum):
    MAKER = "maker"
    TAKER = "taker"
    UNKNOWN = "unknown"


class MarginMode(StrEnum):
    CROSS = "cross"
    ISOLATED = "isolated"
    UNKNOWN = "unknown"


class OrderStatus(StrEnum):
    PENDING_SUBMIT = "pending_submit"
    SUBMITTED = "submitted"
    ACCEPTED = "accepted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELED = "canceled"
    REJECTED = "rejected"
    EXPIRED = "expired"
    REPLACED = "replaced"


class OrderType(StrEnum):
    LIMIT = "limit"
    MARKET = "market"
    STOP = "stop"
    STOP_MARKET = "stop_market"
    TAKE_PROFIT = "take_profit"
    TAKE_PROFIT_MARKET = "take_profit_market"
    TRAILING_STOP_MARKET = "trailing_stop_market"


class OrderTransport(StrEnum):
    STANDARD = "standard"
    CONDITIONAL = "conditional"


class PositionSide(StrEnum):
    BOTH = "both"
    LONG = "long"
    SHORT = "short"


class ReconciliationStatus(StrEnum):
    CLEAN = "clean"
    MISMATCH = "mismatch"
    CORRECTED = "corrected"
    FAILED = "failed"


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class SupportLevel(StrEnum):
    NATIVE = "native"
    EMULATED = "emulated"
    UNSUPPORTED = "unsupported"


class TimeInForce(StrEnum):
    GTC = "gtc"
    IOC = "ioc"
    FOK = "fok"
    GTX = "gtx"
    GTD = "gtd"


class WorkflowStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"
