from __future__ import annotations

from typing import Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import RunStatus
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.research.artifact_ref import ArtifactRef
from qsyntheke.time.timestamp import UtcDateTime


class RunManifest(ContractModel):
    schema_name: Literal["qsyntheke.research.run_manifest"] = "qsyntheke.research.run_manifest"
    schema_version: Literal["1.0.0"] = "1.0.0"

    run_id: NonEmptyText
    system_name: NonEmptyText
    run_type: NonEmptyText
    status: RunStatus
    started_at: UtcDateTime
    completed_at: UtcDateTime | None = None
    input_artifacts: tuple[ArtifactRef, ...] = ()
    output_artifacts: tuple[ArtifactRef, ...] = ()
    notes: str | None = None
    attributes: dict[str, str] = Field(default_factory=dict)

