from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class Annotation:
    annotation_id: str
    ts: datetime
    text: str
    kind: str = "note"
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))
