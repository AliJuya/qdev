from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class ThemeSpec:
    theme_id: str
    title: str
    background: str
    paper: str
    text: str
    grid: str
    accent: str
    positive: str
    negative: str
    muted: str
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))


DARK_THEME = ThemeSpec(
    theme_id="dark",
    title="QuantVisus Dark",
    background="#0b1020",
    paper="#111931",
    text="#e8eefc",
    grid="#2b3553",
    accent="#4fd1c5",
    positive="#2ec27e",
    negative="#ff6b6b",
    muted="#8c99b4",
)


LIGHT_THEME = ThemeSpec(
    theme_id="light",
    title="QuantVisus Light",
    background="#f5f7fb",
    paper="#ffffff",
    text="#192133",
    grid="#d7dfed",
    accent="#006d77",
    positive="#1f9d55",
    negative="#d64545",
    muted="#62718a",
)


THEMES = {
    DARK_THEME.theme_id: DARK_THEME,
    LIGHT_THEME.theme_id: LIGHT_THEME,
}

