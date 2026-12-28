from __future__ import annotations

import pandas as pd

from qmyth.candles.body import body_features
from qmyth.candles.location import location_features
from qmyth.candles.wick import wick_features
from qmyth.flow.participation import participation_features
from qmyth.flow.pressure import pressure_features
from qmyth.flow.taker import taker_features
from qmyth.path.returns import return_frame
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.volatility.compression import compression_features
from qmyth.volatility.expansion import expansion_features


def build_core_feature_frame(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    parts = [
        return_frame(frame, dataset=dataset),
        body_features(frame, dataset=dataset),
        wick_features(frame, dataset=dataset),
        location_features(frame, dataset=dataset),
        compression_features(frame, dataset=dataset),
        taker_features(frame, dataset=dataset),
        pressure_features(frame, dataset=dataset),
        participation_features(frame, dataset=dataset),
        expansion_features(frame, dataset=dataset),
    ]
    return pd.concat(parts, axis=1)
