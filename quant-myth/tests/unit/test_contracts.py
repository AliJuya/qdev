import pandas as pd
import pytest

from qmyth.core.contracts import FeatureContext, FeatureFrame
from qmyth.core.errors import DataContractError


def test_feature_frame_adds_symbol_from_qabyss_context_and_sorts() -> None:
    frame = pd.DataFrame(
        {
            "open_time": pd.to_datetime(["2025-01-01T00:01:00Z", "2025-01-01T00:00:00Z"], utc=True),
            "open": [2.0, 1.0],
            "high": [2.5, 1.5],
            "low": [1.5, 0.5],
            "close": [2.2, 1.2],
            "volume": [20.0, 10.0],
            "close_time": pd.to_datetime(["2025-01-01T00:01:59Z", "2025-01-01T00:00:59Z"], utc=True),
            "quote_volume": [200.0, 100.0],
            "count": [5, 4],
            "taker_buy_volume": [11.0, 6.0],
            "taker_buy_quote_volume": [111.0, 66.0],
            "ignore": [0.0, 0.0],
        }
    )
    frame.attrs["qabyss"] = {
        "dataset": "klines",
        "symbol": "ethusdt",
        "interval": "1m",
        "exchange": "binance",
        "market": "usdm_futures",
        "timestamp_mode": "datetime",
        "numeric_mode": "float64",
    }

    feature_frame = FeatureFrame.from_pandas(frame, dataset="klines")

    assert feature_frame.symbols == ("ETHUSDT",)
    assert feature_frame.data["symbol"].tolist() == ["ETHUSDT", "ETHUSDT"]
    assert feature_frame.data["open_time"].tolist() == sorted(feature_frame.data["open_time"].tolist())
    assert feature_frame.data.attrs["qmyth"]["context"]["interval"] == "1m"


def test_feature_frame_rejects_missing_required_columns() -> None:
    frame = pd.DataFrame(
        {
            "symbol": ["BTCUSDT"],
            "open_time": pd.to_datetime(["2025-01-01T00:00:00Z"], utc=True),
            "open": [1.0],
        }
    )
    context = FeatureContext(dataset="klines", symbol="BTCUSDT")

    with pytest.raises(DataContractError):
        FeatureFrame.from_pandas(frame, dataset="klines", context=context)
