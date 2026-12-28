from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.enums import ArtifactFormat
from qsyntheke.core.invariants import NonEmptyText


class ArtifactRef(ContractModel):
    schema_name: Literal["qsyntheke.research.artifact_ref"] = "qsyntheke.research.artifact_ref"
    schema_version: Literal["1.0.0"] = "1.0.0"

    artifact_id: NonEmptyText
    logical_name: NonEmptyText
    path: NonEmptyText
    format: ArtifactFormat
    content_type: str | None = None
    checksum_sha256: str | None = None

