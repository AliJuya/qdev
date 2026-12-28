from __future__ import annotations

from qvisus.core.specs import DashboardSpec


def export_markdown(dashboard: DashboardSpec) -> str:
    lines = [f"# {dashboard.title}", ""]
    for component in dashboard.components:
        lines.append(f"## {component.title or component.component_id}")
        lines.append(f"- kind: `{component.kind}`")
        lines.append("")
    return "\n".join(lines)

