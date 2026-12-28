from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText


class ComponentSpec(ContractModel):
    schema_name: Literal["qsyntheke.visualization.component_spec"] = "qsyntheke.visualization.component_spec"
    schema_version: Literal["1.0.0"] = "1.0.0"

    component_id: NonEmptyText
    kind: NonEmptyText
    title: str | None = None
    width: int = 12
    payload: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, object] = Field(default_factory=dict)

