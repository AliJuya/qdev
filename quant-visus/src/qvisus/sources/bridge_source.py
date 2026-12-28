from __future__ import annotations

from dataclasses import dataclass
from typing import Any, AsyncIterator

from qvisus.adapters.bridge import QuantBridgeAdapter
from qvisus.contracts.events import (
    BrokerHealthUpdated,
    BrokerProfileUpdated,
    FillRecorded,
    OrderUpdated,
    PortfolioUpdated,
    PositionUpdated,
)
from qvisus.core.time import utc_now
from qvisus.state.live_state import VisualStateStore


@dataclass(slots=True)
class BridgeSource:
    bridge: Any
    profile_id: str
    adapter: QuantBridgeAdapter

    async def initial_snapshot(self) -> VisualStateStore:
        account_state = await self.bridge.get_account_state()
        open_orders = await self.bridge.get_open_orders()
        raw_positions = getattr(account_state, "positions", None)
        positions = tuple(raw_positions) if raw_positions else tuple(await self.bridge.get_positions())
        capabilities = {}
        if hasattr(self.bridge, "adapter") and hasattr(self.bridge.adapter, "capabilities"):
            capability_model = await self.bridge.adapter.capabilities()
            capability_payload = capability_model.model_dump(mode="python", exclude={"schema_version", "venue"})
            capabilities = {str(key): bool(value) if isinstance(value, bool) else value for key, value in capability_payload.items()}
        portfolio = self.adapter.map_portfolio(account_state, profile_id=self.profile_id, open_orders=open_orders)
        mapped_positions = tuple(self.adapter.map_position(item, profile_id=self.profile_id) for item in positions)
        mapped_orders = tuple(self.adapter.map_order(item, profile_id=self.profile_id) for item in open_orders)
        profile = self.adapter.map_profile(
            {
                "profile_id": self.profile_id,
                "venue": portfolio.venue,
                "account_id": portfolio.account_id,
                "account_type": str(getattr(account_state, "account_mode", None) or "trading"),
                "connected": True,
                "last_heartbeat_ts": utc_now(),
                "permissions": (),
                "capabilities": capabilities,
            }
        )
        health = self.adapter.map_health(
            {
                "profile_id": self.profile_id,
                "connected": True,
                "event_stream_lag_ms": None,
                "last_reconciliation_ts": None,
                "warnings": (),
            }
        )
        return VisualStateStore(
            broker_profile=profile,
            broker_health=health,
            portfolio=portfolio,
            positions=mapped_positions,
            orders=mapped_orders,
        )

    async def events(self) -> AsyncIterator[object]:
        async for event in self.bridge.events():
            event_type = str(getattr(event, "event_type", type(event).__name__))
            lowered = event_type.lower()
            if hasattr(event, "fill"):
                fill_snapshot = self.adapter.map_fill(getattr(event, "fill"), profile_id=self.profile_id)
                yield FillRecorded(event_type=event_type, ts=fill_snapshot.ts, snapshot=fill_snapshot)
            if hasattr(event, "new_order"):
                order_snapshot = self.adapter.map_order(getattr(event, "new_order"), profile_id=self.profile_id)
                yield OrderUpdated(event_type=event_type, ts=order_snapshot.ts, snapshot=order_snapshot)
                continue
            if hasattr(event, "order"):
                order_snapshot = self.adapter.map_order(getattr(event, "order"), profile_id=self.profile_id)
                yield OrderUpdated(event_type=event_type, ts=order_snapshot.ts, snapshot=order_snapshot)
                continue
            if hasattr(event, "position"):
                position_snapshot = self.adapter.map_position(getattr(event, "position"), profile_id=self.profile_id)
                yield PositionUpdated(event_type=event_type, ts=position_snapshot.ts, snapshot=position_snapshot)
                continue
            if "disconnect" in lowered:
                health = self.adapter.map_health(
                    {
                        "profile_id": self.profile_id,
                        "connected": False,
                        "event_stream_lag_ms": None,
                        "last_reconciliation_ts": None,
                        "warnings": (str(getattr(event, "reason", "disconnected")),),
                    }
                )
                yield BrokerHealthUpdated(event_type=event_type, ts=utc_now(), snapshot=health)
                continue
            if "reconnect" in lowered:
                health = self.adapter.map_health(
                    {
                        "profile_id": self.profile_id,
                        "connected": True,
                        "event_stream_lag_ms": None,
                        "last_reconciliation_ts": None,
                        "warnings": (),
                    }
                )
                yield BrokerHealthUpdated(event_type=event_type, ts=utc_now(), snapshot=health)
                profile = self.adapter.map_profile(
                    {
                        "profile_id": self.profile_id,
                        "connected": True,
                    }
                )
                yield BrokerProfileUpdated(event_type=event_type, ts=utc_now(), snapshot=profile)
                continue
            if "balance" in lowered:
                account_state = await self.bridge.get_account_state()
                open_orders = await self.bridge.get_open_orders()
                portfolio = self.adapter.map_portfolio(account_state, profile_id=self.profile_id, open_orders=open_orders)
                yield PortfolioUpdated(event_type=event_type, ts=portfolio.ts, snapshot=portfolio)
