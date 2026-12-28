from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class AlertSink:
    alerts: list[str] = field(default_factory=list)

    def emit(self, message: str) -> None:
        self.alerts.append(message)

