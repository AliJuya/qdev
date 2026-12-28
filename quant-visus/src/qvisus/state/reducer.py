from __future__ import annotations

from dataclasses import replace

from qvisus.contracts.events import (
    BrokerHealthUpdated,
    BrokerProfileUpdated,
    FillRecorded,
    OrderUpdated,
    PortfolioUpdated,
    PositionUpdated,
)
from qvisus.state.live_state import VisualStateStore
from qvisus.state.snapshots import upsert_order, upsert_position


def reduce_event(state: VisualStateStore, event: object) -> VisualStateStore:
    if isinstance(event, BrokerProfileUpdated):
        return replace(state, broker_profile=event.snapshot)
    if isinstance(event, BrokerHealthUpdated):
        return replace(state, broker_health=event.snapshot)
    if isinstance(event, PortfolioUpdated):
        return replace(state, portfolio=event.snapshot)
    if isinstance(event, PositionUpdated):
        return replace(state, positions=upsert_position(state.positions, event.snapshot))
    if isinstance(event, OrderUpdated):
        return replace(state, orders=upsert_order(state.orders, event.snapshot))
    if isinstance(event, FillRecorded):
        fills = tuple([*state.fills, event.snapshot][-500:])
        return replace(state, fills=fills)
    return state


class LiveStateReducer:
    def apply(self, state: VisualStateStore, event: object) -> VisualStateStore:
        return reduce_event(state, event)

