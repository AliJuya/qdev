from __future__ import annotations

from typing import Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.time.timestamp import UtcDateTime


class SeriesPoint(ContractModel):
    schema_name: Literal["qsyntheke.visualization.series_point"] = "qsyntheke.visualization.series_point"
    schema_version: Literal["1.0.0"] = "1.0.0"

    ts: UtcDateTime
    value: float


class SeriesSpec(ContractModel):
    schema_name: Literal["qsyntheke.visualization.series_spec"] = "qsyntheke.visualization.series_spec"
    schema_version: Literal["1.0.0"] = "1.0.0"

    series_id: NonEmptyText
    label: NonEmptyText
    points: tuple[SeriesPoint, ...] = ()
    color: str | None = None
    axis: NonEmptyText = "y"
    metadata: dict[str, object] = Field(default_factory=dict)

