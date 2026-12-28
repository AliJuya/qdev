from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WindowSpec:
    length: int
    min_periods: int | None = None

    def __post_init__(self) -> None:
        if self.length <= 0:
            raise ValueError("Window length must be positive")
        if self.min_periods is not None and self.min_periods <= 0:
            raise ValueError("min_periods must be positive when provided")

    @property
    def resolved_min_periods(self) -> int:
        return self.length if self.min_periods is None else self.min_periods
