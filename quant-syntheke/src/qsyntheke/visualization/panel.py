from __future__ import annotations

from typing import Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.visualization.series import SeriesSpec


class PanelSpec(ContractModel):
    schema_name: Literal["qsyntheke.visualization.panel_spec"] = "qsyntheke.visualization.panel_spec"
    schema_version: Literal["1.0.0"] = "1.0.0"

    panel_id: NonEmptyText
    title: NonEmptyText
    series: tuple[SeriesSpec, ...] = ()
    y_axis_label: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)

