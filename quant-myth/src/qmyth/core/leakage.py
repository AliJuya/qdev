from __future__ import annotations

from dataclasses import dataclass

from qmyth.core.errors import LeakageError
from qmyth.core.types import FrameRole


@dataclass(frozen=True)
class LeakageSpec:
    lookahead_bars: int = 0

    def __post_init__(self) -> None:
        if self.lookahead_bars < 0:
            raise ValueError("lookahead_bars cannot be negative")


def assert_causal_feature(*, role: FrameRole, leakage: LeakageSpec) -> None:
    if role == "feature" and leakage.lookahead_bars > 0:
        raise LeakageError("Causal features cannot declare positive lookahead bars")
