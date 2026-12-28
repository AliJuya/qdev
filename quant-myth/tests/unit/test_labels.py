import pytest

from qmyth.labels.future_drawdown import future_drawdown
from qmyth.labels.future_return import future_return
from qmyth.labels.time_to_peak import time_to_future_peak


def test_future_return_and_time_to_peak(sample_klines_frame):
    fwd = future_return(sample_klines_frame, horizon=2)
    peak = time_to_future_peak(sample_klines_frame, horizon=2)

    assert fwd.iloc[0] == pytest.approx((13.0 - 11.0) / 11.0)
    assert peak.iloc[0] == 2.0


def test_future_drawdown(sample_klines_frame):
    frame = sample_klines_frame.copy()
    frame.loc[2, "low"] = 10.0
    dd = future_drawdown(frame, horizon=2)

    assert dd["future_drawdown_2"].iloc[0] == pytest.approx(-1.0)
    assert dd["future_drawdown_pct_2"].iloc[0] == pytest.approx(-1.0 / 11.0)
