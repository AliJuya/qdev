import pandas as pd
import pytest


@pytest.fixture
def sample_klines_frame() -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "symbol": ["BTCUSDT"] * 8,
            "open_time": pd.date_range("2025-01-01", periods=8, freq="5min", tz="UTC"),
            "open": [10.0, 11.0, 12.0, 13.0, 13.5, 14.0, 15.0, 16.0],
            "high": [11.0, 12.0, 13.0, 14.0, 14.5, 15.0, 16.5, 17.0],
            "low": [9.5, 10.5, 11.5, 12.5, 13.0, 13.5, 14.5, 15.5],
            "close": [11.0, 12.0, 13.0, 13.5, 14.0, 15.0, 16.0, 16.5],
            "volume": [100.0, 120.0, 140.0, 160.0, 150.0, 170.0, 180.0, 190.0],
            "close_time": pd.date_range("2025-01-01 00:04:59", periods=8, freq="5min", tz="UTC"),
            "quote_volume": [1100.0, 1440.0, 1820.0, 2160.0, 2100.0, 2550.0, 2880.0, 3135.0],
            "count": [10, 12, 14, 16, 15, 17, 18, 19],
            "taker_buy_volume": [55.0, 70.0, 80.0, 90.0, 85.0, 95.0, 100.0, 105.0],
            "taker_buy_quote_volume": [600.0, 800.0, 950.0, 1100.0, 1050.0, 1300.0, 1500.0, 1650.0],
            "ignore": [0.0] * 8,
        }
    )
    return frame


@pytest.fixture
def panel_klines_frame(sample_klines_frame: pd.DataFrame) -> pd.DataFrame:
    other = sample_klines_frame.copy()
    other["symbol"] = "ETHUSDT"
    other["open"] = other["open"] * 2.0
    other["high"] = other["high"] * 2.0
    other["low"] = other["low"] * 2.0
    other["close"] = other["close"] * 2.0
    other["quote_volume"] = other["quote_volume"] * 2.0
    return pd.concat([sample_klines_frame, other], ignore_index=True)
