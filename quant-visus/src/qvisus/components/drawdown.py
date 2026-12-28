from __future__ import annotations

from qvisus.contracts.panels import PanelSpec
from qvisus.core.specs import ComponentSpec


def drawdown_component(*, component_id: str, panel: PanelSpec, title: str = "Drawdown") -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="drawdown_curve",
        title=title,
        payload={"panel": panel},
    )

