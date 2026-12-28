from __future__ import annotations

from enum import Enum


class EventType(str, Enum):
    RUN_STARTED = "run_started"
    RUN_COMPLETED = "run_completed"
    BAR_RECEIVED = "bar_received"
    TARGET_EMITTED = "target_emitted"
    RISK_EVALUATED = "risk_evaluated"
    ORDER_SUBMITTED = "order_submitted"
    FILL_RECEIVED = "fill_received"
    PORTFOLIO_SNAPSHOT = "portfolio_snapshot"

