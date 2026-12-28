from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class StaticSource:
    payload: Any

    def snapshot(self) -> Any:
        return self.payload

