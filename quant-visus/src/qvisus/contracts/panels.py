from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Mapping

from qvisus.core.invariants import sanitize_metadata


@dataclass(frozen=True, slots=True)
class SeriesPoint:
    ts: datetime
    value: Decimal | float


@dataclass(frozen=True, slots=True)
class SeriesSpec:
    series_id: str
    label: str
    points: tuple[SeriesPoint, ...]
    color: str | None = None
    axis: str = "y"
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "points", tuple(self.points))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class PanelSpec:
    panel_id: str
    title: str
    series: tuple[SeriesSpec, ...]
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "series", tuple(self.series))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

