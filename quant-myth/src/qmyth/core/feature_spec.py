from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from qmyth.core.checks import validate_dataset_name
from qmyth.core.leakage import LeakageSpec, assert_causal_feature
from qmyth.core.types import DatasetName, ExecutionMode, FrameRole
from qmyth.core.warmup import WarmupSpec


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    dataset: DatasetName
    mode: ExecutionMode = "series"
    role: FrameRole = "feature"
    input_columns: tuple[str, ...] = ()
    output_columns: tuple[str, ...] = ()
    parameters: Mapping[str, Any] = field(default_factory=dict)
    warmup: WarmupSpec = field(default_factory=WarmupSpec)
    leakage: LeakageSpec = field(default_factory=LeakageSpec)
    description: str = ""
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        validate_dataset_name(self.dataset)
        if not self.name:
            raise ValueError("FeatureSpec.name is required")
        assert_causal_feature(role=self.role, leakage=self.leakage)
