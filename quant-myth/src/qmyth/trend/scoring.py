from __future__ import annotations

import pandas as pd

from qmyth.flow.participation import participation_features
from qmyth.flow.pressure import pressure_features
from qmyth.path.streaks import consecutive_green
from qmyth.trend.cleanliness import cleanliness_metrics
from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import sigmoid
from qmyth.volatility.compression import compression_features
from qmyth.volatility.expansion import expansion_features
from qmyth.volatility.zscore import rolling_zscore


def rally_imminence_score(
    data: FrameLike,
    *,
    dataset: str = "klines",
    volume_window: int = 72,
    position_window: int = 24,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    vol_z = rolling_zscore(frame, column="volume", window=volume_window, dataset=dataset)
    taker_buy_quote_z = rolling_zscore(frame, column="taker_buy_quote_volume", window=24, dataset=dataset)
    compression = compression_features(frame, short_window=24, long_window=72, dataset=dataset)
    pressure = pressure_features(frame, window=24, short_window=6, dataset=dataset)
    participation = participation_features(frame, window=24, dataset=dataset)
    streak = consecutive_green(frame, dataset=dataset)
    position = concat_series_by_symbol(
        frame.assign(_close=frame["close"].astype(float), _low=frame["low"].astype(float), _high=frame["high"].astype(float)),
        lambda group: (group["_close"] - group["_low"].rolling(position_window, min_periods=max(2, position_window // 2)).min())
        / (group["_high"].rolling(position_window, min_periods=max(2, position_window // 2)).max() - group["_low"].rolling(position_window, min_periods=max(2, position_window // 2)).min()),
    )

    components = pd.DataFrame(
        {
            "ris_vol": sigmoid(vol_z.fillna(0.0) - 1.0, k=2.0),
            "ris_vol_lag": sigmoid(vol_z.shift(1).fillna(0.0) - 0.5, k=2.0),
            "ris_taker": sigmoid(taker_buy_quote_z.fillna(0.0), k=2.0),
            "ris_compression": sigmoid(compression["range_compression_24"].fillna(1.0) - 1.0, k=3.0),
            "ris_position": sigmoid(position.fillna(0.5) - 0.5, k=4.0),
            "ris_pressure": sigmoid(pressure["net_taker_pressure_24"].fillna(0.0), k=20.0),
            "ris_streak": sigmoid(streak.fillna(0.0) - 0.5, k=1.0),
            "ris_trades_minus_vol": sigmoid(participation["trades_minus_volume_z_24"].fillna(0.0), k=2.0),
        },
        index=frame.index,
    )
    weights = {
        "ris_vol": 1.5,
        "ris_vol_lag": 1.0,
        "ris_taker": 1.5,
        "ris_compression": 1.0,
        "ris_position": 1.0,
        "ris_pressure": 0.5,
        "ris_streak": 0.5,
        "ris_trades_minus_vol": 0.5,
    }
    total_weight = sum(weights.values())
    score = sum(weights[name] * components[name] for name in weights) * (100.0 / total_weight)
    components["rally_imminence_score"] = score
    return components


def ignition_score(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    expansion = expansion_features(frame, window=24, dataset=dataset)
    vol_z = rolling_zscore(frame, column="volume", window=24, dataset=dataset)
    taker_buy_quote_z = rolling_zscore(frame, column="taker_buy_quote_volume", window=24, dataset=dataset)
    body_ratio = ((frame["close"].astype(float) - frame["open"].astype(float)).abs()) / (
        frame["high"].astype(float) - frame["low"].astype(float)
    ).replace(0.0, pd.NA)
    score_parts = pd.DataFrame(
        {
            "ign_range_expansion": sigmoid(expansion["range_expansion_z_24"].fillna(0.0) - 1.5, k=2.0),
            "ign_volume": sigmoid(vol_z.fillna(0.0) - 1.5, k=2.0),
            "ign_breakout": expansion["breakout_high_24"].fillna(0.0),
            "ign_taker": sigmoid(taker_buy_quote_z.fillna(0.0), k=2.0),
            "ign_body": sigmoid((3.0 * body_ratio.fillna(0.0)) - 1.5, k=1.0),
        },
        index=frame.index,
    )
    weights = {
        "ign_range_expansion": 1.5,
        "ign_volume": 1.5,
        "ign_breakout": 1.5,
        "ign_taker": 1.0,
        "ign_body": 1.0,
    }
    total_weight = sum(weights.values())
    score_parts["ignition_score"] = sum(weights[name] * score_parts[name] for name in weights) * (100.0 / total_weight)
    return score_parts


def cleanliness_score(
    data: FrameLike,
    *,
    window: int = 12,
    dataset: str = "klines",
) -> pd.Series:
    series = cleanliness_metrics(data, window=window, dataset=dataset)[f"cleanliness_score_{window}"]
    series.name = "cleanliness_score"
    return series
