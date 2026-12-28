import pytest

from qmyth.flow.dpr import dpr
from qmyth.flow.participation import participation_features
from qmyth.flow.pressure import pressure_features
from qmyth.flow.taker import taker_features


def test_taker_and_pressure_features(sample_klines_frame):
    taker = taker_features(sample_klines_frame)
    pressure = pressure_features(sample_klines_frame, window=3, short_window=2)

    assert taker["taker_buy_ratio"].iloc[0] == pytest.approx(600.0 / 1100.0)
    assert pressure["aggressive_quote_delta"].iloc[0] == pytest.approx(100.0)


def test_dpr_and_participation(sample_klines_frame):
    dpr_series = dpr(sample_klines_frame, window=3)
    participation = participation_features(sample_klines_frame, window=3)

    assert dpr_series.iloc[-1] >= 0.5
    assert participation["avg_trade_size"].iloc[0] == pytest.approx(110.0)
