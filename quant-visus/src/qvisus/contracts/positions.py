from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class PositionSnapshot:
    ts: datetime
    profile_id: str
    account_id: str
    venue: str
    symbol: str
    side: str
    quantity: Decimal
    entry_price: Decimal
    mark_price: Decimal
    notional: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal | None
    liquidation_price: Decimal | None
    margin_mode: str | None
    leverage: Decimal | None
    strategy_id: str | None
    signal_id: str | None
    stop_loss: Decimal | None
    take_profit: Decimal | None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

