from __future__ import annotations

from typing import Literal

from pydantic import Field

from qsyntheke.core.base import ContractModel
from qsyntheke.core.invariants import NonEmptyText
from qsyntheke.visualization.component import ComponentSpec


class DashboardSpec(ContractModel):
    schema_name: Literal["qsyntheke.visualization.dashboard_spec"] = "qsyntheke.visualization.dashboard_spec"
    schema_version: Literal["1.0.0"] = "1.0.0"

    dashboard_id: NonEmptyText
    title: NonEmptyText
    components: tuple[ComponentSpec, ...] = ()
    metadata: dict[str, object] = Field(default_factory=dict)

