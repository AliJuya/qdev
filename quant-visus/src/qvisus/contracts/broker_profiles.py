from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class BrokerProfileSnapshot:
    profile_id: str
    venue: str
    account_id: str
    account_type: str
    connected: bool
    last_heartbeat_ts: datetime | None
    permissions: tuple[str, ...]
    capabilities: Mapping[str, bool]
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "permissions", tuple(self.permissions))
        object.__setattr__(self, "capabilities", sanitize_metadata(self.capabilities))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class BrokerHealthSnapshot:
    profile_id: str
    connected: bool
    event_stream_lag_ms: int | None
    last_reconciliation_ts: datetime | None
    rate_limit_usage: Mapping[str, float] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "rate_limit_usage", sanitize_metadata(self.rate_limit_usage))
        object.__setattr__(self, "warnings", tuple(self.warnings))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

