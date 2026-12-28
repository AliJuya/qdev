from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WarmupSpec:
    bars: int = 0

    def __post_init__(self) -> None:
        if self.bars < 0:
            raise ValueError("Warmup bars cannot be negative")

    @property
    def required_history(self) -> int:
        return self.bars

    def combine(self, other: WarmupSpec) -> WarmupSpec:
        return WarmupSpec(bars=max(self.bars, other.bars))
