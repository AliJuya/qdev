from __future__ import annotations

from qvisus.contracts.panels import PanelSpec
from qvisus.core.specs import ComponentSpec


def equity_curve_component(*, component_id: str, panel: PanelSpec, title: str = "Equity Curve") -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="equity_curve",
        title=title,
        payload={"panel": panel},
    )

