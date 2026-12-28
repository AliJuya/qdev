from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from qmyth.core.errors import FeatureRegistrationError
from qmyth.core.feature_spec import FeatureSpec


@dataclass(frozen=True)
class RegisteredFeature:
    spec: FeatureSpec
    func: Callable[..., Any]


class FeatureRegistry:
    def __init__(self) -> None:
        self._items: dict[str, RegisteredFeature] = {}

    def register(self, spec: FeatureSpec, func: Callable[..., Any]) -> Callable[..., Any]:
        if spec.name in self._items:
            raise FeatureRegistrationError(f"Feature already registered: {spec.name}")
        self._items[spec.name] = RegisteredFeature(spec=spec, func=func)
        return func

    def decorator(self, spec: FeatureSpec):
        def _wrap(func: Callable[..., Any]) -> Callable[..., Any]:
            return self.register(spec, func)

        return _wrap

    def get(self, name: str) -> RegisteredFeature:
        try:
            return self._items[name]
        except KeyError as exc:
            raise FeatureRegistrationError(f"Unknown feature: {name}") from exc

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._items))


FEATURE_REGISTRY = FeatureRegistry()
