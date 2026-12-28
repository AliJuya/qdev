from __future__ import annotations

from qvisus.contracts.broker_profiles import BrokerHealthSnapshot
from qvisus.core.specs import ComponentSpec


def broker_health_component(*, component_id: str, snapshot: BrokerHealthSnapshot) -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="broker_health",
        title="Broker Health",
        payload={"snapshot": snapshot},
    )

