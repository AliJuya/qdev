from __future__ import annotations

from qvisus.components.metric_card import metric_card_component
from qvisus.components.table import table_component
from qvisus.contracts.runs import RunArtifactSet
from qvisus.core.ids import slugify
from qvisus.core.layout import GridItem, GridLayoutSpec
from qvisus.core.specs import DashboardSpec


def build_run_dashboard(artifacts: RunArtifactSet) -> DashboardSpec:
    manifest_rows = tuple({"field": key, "value": value} for key, value in {
        "run_id": artifacts.manifest.run_id,
        "app_name": artifacts.manifest.app_name,
        "mode": artifacts.manifest.mode,
        "data_path": artifacts.manifest.data_path,
        "config_digest": artifacts.manifest.config_digest,
    }.items())
    summary = artifacts.summary
    components = [
        metric_card_component(component_id="run-id", label="Run Id", value=artifacts.manifest.run_id),
        metric_card_component(component_id="mode", label="Mode", value=artifacts.manifest.mode or "-"),
        table_component(component_id="manifest", title="Manifest", columns=("field", "value"), rows=manifest_rows),
    ]
    if summary is not None:
        components.append(metric_card_component(component_id="pnl", label="PnL", value=str(summary.pnl)))
    items = [
        GridItem(component_id="run-id", width=3),
        GridItem(component_id="mode", width=3),
        GridItem(component_id="manifest", width=12),
    ]
    if summary is not None:
        items.append(GridItem(component_id="pnl", width=3))
    layout = GridLayoutSpec(
        items=tuple(items),
    )
    return DashboardSpec(
        dashboard_id=f"run-dashboard-{slugify(artifacts.manifest.run_id)}",
        title=f"Run Dashboard: {artifacts.manifest.run_id}",
        components=tuple(components),
        layout=layout,
        metadata={"run_id": artifacts.manifest.run_id},
    )
