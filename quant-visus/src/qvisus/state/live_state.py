from __future__ import annotations

from dataclasses import dataclass, field, replace

from qvisus.contracts.broker_profiles import BrokerHealthSnapshot, BrokerProfileSnapshot
from qvisus.contracts.fills import FillSnapshot
from qvisus.contracts.live import VisualState
from qvisus.contracts.orders import OrderSnapshot
from qvisus.contracts.portfolio import PortfolioSnapshot
from qvisus.contracts.positions import PositionSnapshot


@dataclass(frozen=True, slots=True)
class VisualStateStore:
    broker_profile: BrokerProfileSnapshot | None = None
    broker_health: BrokerHealthSnapshot | None = None
    portfolio: PortfolioSnapshot | None = None
    positions: tuple[PositionSnapshot, ...] = field(default_factory=tuple)
    orders: tuple[OrderSnapshot, ...] = field(default_factory=tuple)
    fills: tuple[FillSnapshot, ...] = field(default_factory=tuple)

    def snapshot(self) -> VisualState:
        last_event_ts = None
        timestamps = [item.ts for item in (*self.positions, *self.orders, *self.fills) if getattr(item, "ts", None) is not None]
        if self.portfolio is not None:
            timestamps.append(self.portfolio.ts)
        if timestamps:
            last_event_ts = max(timestamps)
        return VisualState(
            broker_profile=self.broker_profile,
            broker_health=self.broker_health,
            portfolio=self.portfolio,
            positions=self.positions,
            orders=self.orders,
            fills=self.fills,
            last_event_ts=last_event_ts,
        )

    def with_update(self, **changes):
        return replace(self, **changes)

