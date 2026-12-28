from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from qvisus.core.invariants import sanitize_metadata
from qvisus.core.themes import DARK_THEME, ThemeSpec
from qvisus.core.time import utc_now


@dataclass(frozen=True, slots=True)
class RenderContext:
    theme: ThemeSpec = DARK_THEME
    generated_at: str = field(default_factory=lambda: utc_now().isoformat())
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

