from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class OrderSnapshot:
    ts: datetime
    profile_id: str
    account_id: str
    venue: str
    symbol: str
    order_id: str | None
    client_order_id: str
    side: str
    order_type: str
    status: str
    quantity: Decimal
    filled_quantity: Decimal
    remaining_quantity: Decimal
    price: Decimal | None
    stop_price: Decimal | None
    avg_fill_price: Decimal | None
    reduce_only: bool | None
    post_only: bool | None
    time_in_force: str | None
    strategy_id: str | None
    signal_id: str | None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

