from __future__ import annotations

from typing import Any, Mapping

from qvisus.core.specs import ComponentSpec


def table_component(
    *,
    component_id: str,
    title: str,
    columns: tuple[str, ...],
    rows: tuple[Mapping[str, Any], ...],
) -> ComponentSpec:
    return ComponentSpec(
        component_id=component_id,
        kind="table",
        title=title,
        payload={"columns": columns, "rows": rows},
    )

