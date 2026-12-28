from __future__ import annotations

from dataclasses import dataclass


CONTRACT_VERSION = "1.0"
SPEC_VERSION = "1.0"


def schema_id(kind: str, version: str = CONTRACT_VERSION) -> str:
    return f"{kind}.v{version}"


@dataclass(frozen=True, slots=True)
class VersionTag:
    kind: str
    version: str

