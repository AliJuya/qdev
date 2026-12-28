from __future__ import annotations

from collections.abc import Callable

from qbridge.adapters.protocol import BrokerAdapter


AdapterFactory = Callable[[], BrokerAdapter]


class AdapterRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, AdapterFactory] = {}

    def register(self, name: str, factory: AdapterFactory) -> None:
        self._factories[name] = factory

    def create(self, name: str) -> BrokerAdapter:
        return self._factories[name]()
