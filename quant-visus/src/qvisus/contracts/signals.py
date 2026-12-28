from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class SignalRecord:
    signal_id: str
    ts: datetime
    symbol: str
    side: str
    score: Decimal | None = None
    reason_codes: tuple[str, ...] = ()
    strategy_id: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "reason_codes", tuple(self.reason_codes))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

