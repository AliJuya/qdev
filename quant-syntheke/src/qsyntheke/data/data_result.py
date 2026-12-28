from __future__ import annotations

from typing import Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.research.artifact_ref import ArtifactRef


class DataResult(ContractModel):
    schema_name: Literal["qsyntheke.data.data_result"] = "qsyntheke.data.data_result"
    schema_version: Literal["1.0.0"] = "1.0.0"

    request_id: NonEmptyText
    dataset_name: NonEmptyText
    row_count: int = 0
    symbol_count: int = 0
    column_names: tuple[NonEmptyText, ...] = ()
    artifact: ArtifactRef | None = None
    metadata: dict[str, str] = Field(default_factory=dict)

