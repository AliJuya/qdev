from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class FillSnapshot:
    ts: datetime
    profile_id: str
    account_id: str
    venue: str
    symbol: str
    fill_id: str
    order_id: str | None
    client_order_id: str
    side: str
    quantity: Decimal
    price: Decimal
    fee: Decimal | None
    fee_asset: str | None
    strategy_id: str | None
    signal_id: str | None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

