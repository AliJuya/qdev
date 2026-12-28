import pytest

from qmyth.candles.body import body_features
from qmyth.candles.location import location_features
from qmyth.candles.quality import bar_quality
from qmyth.candles.quantization import quantization_metrics
from qmyth.candles.wick import wick_features


def test_body_wick_and_location_features(sample_klines_frame):
    body = body_features(sample_klines_frame)
    wick = wick_features(sample_klines_frame)
    location = location_features(sample_klines_frame)

    assert body["body"].iloc[0] == pytest.approx(1.0)
    assert wick["upper_wick"].iloc[0] == pytest.approx(0.0)
    assert location["close_location_in_bar"].iloc[0] == pytest.approx((11.0 - 9.5) / (11.0 - 9.5))


def test_quality_and_quantization(sample_klines_frame):
    quality = bar_quality(sample_klines_frame)
    quant = quantization_metrics(sample_klines_frame, window=4)

    assert quality.between(0.0, 1.0).all()
    assert quant["close_unique_ratio_4"].iloc[-1] == pytest.approx(1.0)
