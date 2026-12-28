from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from qvisus.core.invariants import sanitize_metadata
from qvisus.core.layout import GridLayoutSpec
from qvisus.core.versioning import SPEC_VERSION, schema_id


@dataclass(frozen=True, slots=True)
class ComponentSpec:
    component_id: str
    kind: str
    title: str | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)
    spec_version: str = SPEC_VERSION
    schema: str = schema_id("component_spec", SPEC_VERSION)

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", sanitize_metadata(self.payload))
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))


@dataclass(frozen=True, slots=True)
class DashboardSpec:
    dashboard_id: str
    title: str
    components: tuple[ComponentSpec, ...]
    layout: GridLayoutSpec
    metadata: Mapping[str, Any] = field(default_factory=dict)
    spec_version: str = SPEC_VERSION
    schema: str = schema_id("dashboard_spec", SPEC_VERSION)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", sanitize_metadata(self.metadata))

