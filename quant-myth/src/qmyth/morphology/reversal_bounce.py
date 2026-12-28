from __future__ import annotations

import pandas as pd

from qmyth.candles.location import location_features
from qmyth.candles.wick import wick_features
from qmyth.flow.pressure import pressure_features
from qmyth.location.support import support_levels
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import sigmoid


def reversal_bounce_score(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    wick = wick_features(frame, dataset=dataset)
    location = location_features(frame, dataset=dataset)
    pressure = pressure_features(frame, window=24, short_window=6, dataset=dataset)["cum_taker_pressure_6"].fillna(0.0)
    support = support_levels(frame, window=24, dataset=dataset)["distance_to_support_pct_24"].fillna(0.0)
    score = (
        0.35 * sigmoid((wick["lower_wick_ratio"].fillna(0.0) * 3.0) - 1.0, k=1.0)
        + 0.25 * location["close_near_high"].fillna(0.0)
        + 0.20 * sigmoid(pressure, k=10.0)
        + 0.20 * sigmoid(-support, k=10.0)
    )
    return pd.DataFrame(
        {
            "reversal_lower_wick_ratio": wick["lower_wick_ratio"],
            "reversal_close_near_high": location["close_near_high"],
            "reversal_pressure": pressure,
            "reversal_distance_to_support_pct": support,
            "reversal_bounce_score": score,
        },
        index=frame.index,
    )
