from __future__ import annotations

from typing import Any

from qvisus.core.specs import ComponentSpec


def metric_card_component(*, component_id: str, label: str, value: Any, subtitle: str | None = None) -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="metric_card",
        title=label,
        payload={"label": label, "value": value, "subtitle": subtitle},
    )

