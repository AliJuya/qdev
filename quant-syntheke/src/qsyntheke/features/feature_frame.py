from __future__ import annotations

from typing import Literal

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.research.artifact_ref import ArtifactRef


class FeatureFrame(ContractModel):
    schema_name: Literal["qsyntheke.features.feature_frame"] = "qsyntheke.features.feature_frame"
    schema_version: Literal["1.0.0"] = "1.0.0"

    frame_id: NonEmptyText
    feature_set_name: NonEmptyText
    row_count: int = 0
    column_names: tuple[NonEmptyText, ...] = ()
    source_request_id: NonEmptyText | None = None
    artifact: ArtifactRef | None = None

