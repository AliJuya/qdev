from __future__ import annotations

from dataclasses import dataclass


def ema_update(*, previous: float | None, value: float, alpha: float) -> float:
    if not 0.0 < alpha <= 1.0:
        raise ValueError("alpha must be in the interval (0, 1]")
    if previous is None:
        return float(value)
    return float((alpha * value) + ((1.0 - alpha) * previous))


@dataclass
class OnlineMeanVariance:
    count: int = 0
    mean: float = 0.0
    m2: float = 0.0

    def update(self, value: float) -> OnlineMeanVariance:
        self.count += 1
        delta = float(value) - self.mean
        self.mean += delta / float(self.count)
        delta2 = float(value) - self.mean
        self.m2 += delta * delta2
        return self

    @property
    def variance(self) -> float:
        if self.count < 2:
            return 0.0
        return self.m2 / float(self.count - 1)

    @property
    def std(self) -> float:
        return self.variance**0.5
