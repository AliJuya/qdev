import pytest

from qmyth.regression.anchored import anchored_ols
from qmyth.regression.rolling import rolling_ols


def test_rolling_regression_on_linear_series(sample_klines_frame):
    frame = sample_klines_frame.copy()
    frame["close"] = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    frame["open"] = frame["close"]
    frame["high"] = frame["close"] + 0.5
    frame["low"] = frame["close"] - 0.5

    metrics = rolling_ols(frame, window=4)
    assert metrics["rolling_slope_4"].iloc[-1] == pytest.approx(1.0)
    assert metrics["rolling_r2_4"].iloc[-1] == pytest.approx(1.0)


def test_anchored_regression(sample_klines_frame):
    frame = sample_klines_frame.copy()
    frame["close"] = [2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0]
    frame["open"] = frame["close"]
    frame["high"] = frame["close"] + 1.0
    frame["low"] = frame["close"] - 1.0

    metrics = anchored_ols(frame, min_periods=3)
    assert metrics["anchored_slope"].iloc[-1] == pytest.approx(2.0)
    assert metrics["anchored_r2"].iloc[-1] == pytest.approx(1.0)
