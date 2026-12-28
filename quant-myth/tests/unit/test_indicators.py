import pytest

from qmyth.indicators.atr import atr
from qmyth.indicators.ema import ema
from qmyth.indicators.sma import sma
from qmyth.indicators.true_range import true_range
from qmyth.indicators.vwap import bar_vwap


def test_true_range_and_atr(sample_klines_frame):
    tr = true_range(sample_klines_frame)
    atr_series = atr(sample_klines_frame, period=3)

    assert tr.iloc[0] == pytest.approx(1.5)
    assert atr_series.iloc[-1] > 0.0
    assert atr(sample_klines_frame, period=3, normalize_by="close").iloc[-1] < 1.0


def test_ema_and_sma(sample_klines_frame):
    ema_series = ema(sample_klines_frame, period=3)
    sma_series = sma(sample_klines_frame, period=3, min_periods=3)

    assert ema_series.name == "ema_3"
    assert ema_series.iloc[-1] == pytest.approx(15.8046875)
    assert sma_series.iloc[-1] == pytest.approx(15.833333333333334)
    assert sma_series.iloc[1] != sma_series.iloc[1]


def test_bar_vwap(sample_klines_frame):
    vwap = bar_vwap(sample_klines_frame)
    assert vwap.iloc[0] == pytest.approx(11.0)
