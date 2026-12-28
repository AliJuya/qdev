from __future__ import annotations

from qvisus.api import render_backtest_run


def test_backtest_renderer_returns_html(sample_run_dir) -> None:
    html = render_backtest_run(sample_run_dir)
    assert isinstance(html, str)
    assert "Backtest Dashboard" in html
    assert "Plotly.newPlot" in html

