from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class MetricsSink:
    counters: dict[str, int] = field(default_factory=dict)

    def incr(self, key: str, value: int = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + value

