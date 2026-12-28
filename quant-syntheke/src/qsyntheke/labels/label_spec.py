from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText


class LabelSpec(ContractModel):
    schema_name: Literal["qsyntheke.labels.label_spec"] = "qsyntheke.labels.label_spec"
    schema_version: Literal["1.0.0"] = "1.0.0"

    label_name: NonEmptyText
    engine_name: NonEmptyText | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)

