import pytest

from qmyth.path.displacement import displacement
from qmyth.path.drawdown import drawdown_metrics
from qmyth.path.efficiency import efficiency_ratio
from qmyth.path.returns import log_return
from qmyth.path.streaks import consecutive_green


def test_log_return_and_displacement(sample_klines_frame):
    ret = log_return(sample_klines_frame, periods=1)
    disp = displacement(sample_klines_frame, window=3)

    assert ret.iloc[1] > 0.0
    assert disp.iloc[2] == pytest.approx(2.0)


def test_efficiency_ratio_and_streaks(sample_klines_frame):
    er = efficiency_ratio(sample_klines_frame, window=4)
    streak = consecutive_green(sample_klines_frame)

    assert er.iloc[-1] == pytest.approx(1.0)
    assert streak.iloc[-1] == 8


def test_drawdown_metrics(sample_klines_frame):
    metrics = drawdown_metrics(sample_klines_frame)
    assert metrics["drawdown"].iloc[0] == 0.0
    assert metrics["max_drawdown"].max() >= 0.0
