from __future__ import annotations

import pandas as pd

from qmyth.candles.body import body_features
from qmyth.flow.pressure import pressure_features
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import sigmoid
from qmyth.volatility.expansion import expansion_features
from qmyth.volatility.zscore import rolling_zscore


def explosive_score(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    expansion = expansion_features(frame, window=24, dataset=dataset)
    volume_z = rolling_zscore(frame, column="volume", window=24, dataset=dataset).fillna(0.0)
    taker_z = rolling_zscore(frame, column="taker_buy_quote_volume", window=24, dataset=dataset).fillna(0.0)
    body_ratio = body_features(frame, dataset=dataset)["body_ratio"].fillna(0.0)
    pressure = pressure_features(frame, window=24, short_window=6, dataset=dataset)["cum_taker_pressure_6"].fillna(0.0)
    score = (
        0.30 * sigmoid(expansion["range_expansion_z_24"].fillna(0.0) - 1.0, k=2.0)
        + 0.25 * sigmoid(volume_z - 1.0, k=2.0)
        + 0.20 * sigmoid(taker_z, k=2.0)
        + 0.15 * sigmoid((3.0 * body_ratio) - 1.25, k=1.0)
        + 0.10 * sigmoid(pressure, k=10.0)
    )
    return pd.DataFrame(
        {
            "explosive_range_expansion": expansion["range_expansion_z_24"],
            "explosive_volume_z": volume_z,
            "explosive_taker_z": taker_z,
            "explosive_body_ratio": body_ratio,
            "explosive_score": score,
        },
        index=frame.index,
    )
