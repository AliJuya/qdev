from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class GridItem:
    component_id: str
    width: int = 12
    height: int | None = None


@dataclass(frozen=True, slots=True)
class GridLayoutSpec:
    kind: str = "grid"
    columns: int = 12
    items: tuple[GridItem, ...] = field(default_factory=tuple)

