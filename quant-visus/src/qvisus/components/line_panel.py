from __future__ import annotations

from qvisus.contracts.panels import PanelSpec
from qvisus.core.specs import ComponentSpec


def line_panel_component(*, component_id: str, panel: PanelSpec, title: str | None = None) -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="line_panel",
        title=title or panel.title,
        payload={"panel": panel},
    )

