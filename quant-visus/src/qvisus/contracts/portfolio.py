from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class PortfolioSnapshot:
    ts: datetime
    profile_id: str
    account_id: str
    venue: str
    equity: Decimal
    cash: Decimal
    available_balance: Decimal | None
    margin_used: Decimal | None
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    open_position_count: int
    open_order_count: int
    exposure_by_symbol: Mapping[str, Decimal]
    exposure_by_strategy: Mapping[str, Decimal]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "exposure_by_symbol", sanitize_metadata(self.exposure_by_symbol))
        object.__setattr__(self, "exposure_by_strategy", sanitize_metadata(self.exposure_by_strategy))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

