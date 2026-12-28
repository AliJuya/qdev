from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from qvisus.adapters.bridge import QuantBridgeAdapter
from qvisus.core.errors import LiveRuntimeNotReadyError
from qvisus.sources.bridge_source import BridgeSource
from qvisus.state.live_state import VisualStateStore
from qvisus.state.reducer import LiveStateReducer


@dataclass(slots=True)
class BridgeLiveRuntime:
    profile: str
    bridge: Any | None = None
    source: BridgeSource | None = None
    reducer: LiveStateReducer = field(default_factory=LiveStateReducer)
    state: VisualStateStore = field(default_factory=VisualStateStore)

    def attach_bridge(self, bridge: Any) -> None:
        self.bridge = bridge
        self.source = BridgeSource(bridge=bridge, profile_id=self.profile, adapter=QuantBridgeAdapter())

    async def bootstrap(self) -> VisualStateStore:
        return await self.refresh_snapshot()

    async def refresh_snapshot(self) -> VisualStateStore:
        if self.source is None:
            raise LiveRuntimeNotReadyError("No QuantBridge instance is attached to the live runtime.")
        self.state = await self.source.initial_snapshot()
        return self.state

    async def run_once(self) -> VisualStateStore:
        if self.source is None:
            raise LiveRuntimeNotReadyError("No QuantBridge instance is attached to the live runtime.")
        async for event in self.source.events():
            self.state = self.reducer.apply(self.state, event)
            return self.state
        return self.state
