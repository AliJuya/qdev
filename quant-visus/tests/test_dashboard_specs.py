from __future__ import annotations

from qvisus.adapters.quantos import QuantOSArtifactAdapter
from qvisus.config.dashboard_loader import load_dashboard_config
from qvisus.dashboards.backtest_dashboard import build_backtest_dashboard


def test_load_dashboard_config_reads_static_backtest_yaml() -> None:
    config = load_dashboard_config("configs/dashboards/backtest_dashboard.yaml")
    assert config.dashboard_id == "backtest_dashboard"
    assert config.source.kind == "quantos_backtest"
    assert config.theme == "dark"


def test_backtest_dashboard_spec_is_versioned(sample_run_dir) -> None:
    artifacts = QuantOSArtifactAdapter().load_run(sample_run_dir)
    spec = build_backtest_dashboard(artifacts)
    assert spec.spec_version == "1.0"
    assert spec.schema == "dashboard_spec.v1.0"

