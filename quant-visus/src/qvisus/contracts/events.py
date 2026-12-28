from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from qvisus.contracts.broker_profiles import BrokerHealthSnapshot, BrokerProfileSnapshot
from qvisus.contracts.fills import FillSnapshot
from qvisus.contracts.orders import OrderSnapshot
from qvisus.contracts.portfolio import PortfolioSnapshot
from qvisus.contracts.positions import PositionSnapshot


@dataclass(frozen=True, slots=True)
class VisualEvent:
    event_type: str
    ts: datetime


@dataclass(frozen=True, slots=True)
class BrokerProfileUpdated(VisualEvent):
    snapshot: BrokerProfileSnapshot


@dataclass(frozen=True, slots=True)
class BrokerHealthUpdated(VisualEvent):
    snapshot: BrokerHealthSnapshot


@dataclass(frozen=True, slots=True)
class PortfolioUpdated(VisualEvent):
    snapshot: PortfolioSnapshot


@dataclass(frozen=True, slots=True)
class PositionUpdated(VisualEvent):
    snapshot: PositionSnapshot


@dataclass(frozen=True, slots=True)
class OrderUpdated(VisualEvent):
    snapshot: OrderSnapshot


@dataclass(frozen=True, slots=True)
class FillRecorded(VisualEvent):
    snapshot: FillSnapshot

