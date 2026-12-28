import pandas as pd

from qmyth.adapters.abyss import AbyssFrameSource
from qmyth.core.constants import KLINE_SOURCE_COLUMNS


class FakeAbyssAPI:
    def __init__(self) -> None:
        self.calls = []

    def read(self, **kwargs):
        self.calls.append(kwargs)
        frame = pd.DataFrame(
            {
                "open_time": pd.to_datetime(["2025-01-01T00:01:00Z", "2025-01-01T00:00:00Z"], utc=True),
                "open": [2.0, 1.0],
                "high": [3.0, 2.0],
                "low": [1.0, 0.5],
                "close": [2.5, 1.5],
                "volume": [200.0, 100.0],
                "close_time": pd.to_datetime(["2025-01-01T00:01:59Z", "2025-01-01T00:00:59Z"], utc=True),
                "quote_volume": [201.0, 101.0],
                "count": [20, 10],
                "taker_buy_volume": [110.0, 60.0],
                "taker_buy_quote_volume": [111.0, 61.0],
                "ignore": [0.0, 0.0],
            }
        )
        frame.attrs["qabyss"] = {
            "dataset": "klines",
            "symbol": "BTCUSDT",
            "interval": "1m",
            "exchange": "binance",
            "market": "usdm_futures",
            "timestamp_mode": "datetime",
            "numeric_mode": "float64",
        }
        return frame


def test_abyss_adapter_uses_full_kline_column_contract_by_default() -> None:
    fake = FakeAbyssAPI()
    source = AbyssFrameSource(abyss_api=fake)

    feature_frame = source.read_klines(symbols="btcusdt", interval="1m")

    assert fake.calls[0]["columns"] == KLINE_SOURCE_COLUMNS
    assert fake.calls[0]["include_symbol_column"] is True
    assert feature_frame.data["symbol"].tolist() == ["BTCUSDT", "BTCUSDT"]
    assert feature_frame.data["open_time"].tolist() == sorted(feature_frame.data["open_time"].tolist())
