from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RemoteFileInfo:
    url: str
    content_length: int | None
    last_modified: str | None
