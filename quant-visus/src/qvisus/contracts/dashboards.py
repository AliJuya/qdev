from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class DashboardDefinition:
    dashboard_id: str
    title: str
    source_kind: str
    renderer_kind: str
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

