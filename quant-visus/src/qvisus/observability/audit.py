from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class AuditTrail:
    events: list[str] = field(default_factory=list)

    def record(self, message: str) -> None:
        self.events.append(message)

