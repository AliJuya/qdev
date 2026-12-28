from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from qmyth.core.contracts import FeatureFrame
from qmyth.core.registry import FEATURE_REGISTRY, FeatureRegistry


@dataclass(frozen=True)
class ExecutionRequest:
    feature_name: str
    parameters: Mapping[str, Any] = field(default_factory=dict)


class FeatureEngine:
    def __init__(self, registry: FeatureRegistry | None = None) -> None:
        self.registry = registry or FEATURE_REGISTRY

    def compute(self, frame: FeatureFrame, request: ExecutionRequest) -> Any:
        registered = self.registry.get(request.feature_name)
        frame.require_columns(*registered.spec.input_columns)
        return registered.func(frame, **dict(request.parameters))
