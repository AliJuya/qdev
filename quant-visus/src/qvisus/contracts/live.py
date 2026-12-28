from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from qvisus.contracts.broker_profiles import BrokerHealthSnapshot, BrokerProfileSnapshot
from qvisus.contracts.fills import FillSnapshot
from qvisus.contracts.orders import OrderSnapshot
from qvisus.contracts.portfolio import PortfolioSnapshot
from qvisus.contracts.positions import PositionSnapshot


@dataclass(frozen=True, slots=True)
class VisualState:
    broker_profile: BrokerProfileSnapshot | None = None
    broker_health: BrokerHealthSnapshot | None = None
    portfolio: PortfolioSnapshot | None = None
    positions: tuple[PositionSnapshot, ...] = field(default_factory=tuple)
    orders: tuple[OrderSnapshot, ...] = field(default_factory=tuple)
    fills: tuple[FillSnapshot, ...] = field(default_factory=tuple)
    last_event_ts: datetime | None = None

