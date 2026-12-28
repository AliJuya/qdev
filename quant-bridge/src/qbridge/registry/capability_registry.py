from __future__ import annotations

from qbridge.contracts.capabilities import BrokerCapabilities


class CapabilityRegistry:
    def __init__(self) -> None:
        self._capabilities: dict[str, BrokerCapabilities] = {}

    def put(self, capabilities: BrokerCapabilities) -> None:
        self._capabilities[capabilities.venue] = capabilities

    def get(self, venue: str) -> BrokerCapabilities | None:
        return self._capabilities.get(venue)
