from __future__ import annotations

from pathlib import Path

import yaml

from qvisus.config.defaults import DEFAULT_THEME_ID
from qvisus.config.schema import DashboardRenderConfig, DashboardSourceConfig


def load_dashboard_config(path: str | Path) -> DashboardRenderConfig:
    payload = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    source = payload.get("source") or {}
    options = {k: v for k, v in payload.items() if k not in {"dashboard_id", "title", "theme", "source"}}
    return DashboardRenderConfig(
        dashboard_id=str(payload["dashboard_id"]),
        title=payload.get("title"),
        theme=str(payload.get("theme") or DEFAULT_THEME_ID),
        source=DashboardSourceConfig(kind=str(source["kind"]), options={k: v for k, v in source.items() if k != "kind"}),
        options=options,
    )

