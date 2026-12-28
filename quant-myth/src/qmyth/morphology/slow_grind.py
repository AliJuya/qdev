from __future__ import annotations

import pandas as pd

from qmyth.path.efficiency import efficiency_ratio
from qmyth.trend.cleanliness import cleanliness_metrics
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import sigmoid
from qmyth.volatility.compression import compression_features


def slow_grind_score(
    data: FrameLike,
    *,
    window: int = 12,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    er = efficiency_ratio(frame, window=window, dataset=dataset)
    cleanliness = cleanliness_metrics(frame, window=window, dataset=dataset)[f"cleanliness_score_{window}"]
    compression = compression_features(frame, short_window=window, long_window=max(window * 3, window + 1), dataset=dataset)
    vol_ratio = compression[f"vol_ratio_{window}_{max(window * 3, window + 1)}"].fillna(1.0)
    score = (
        0.4 * er.fillna(0.0)
        + 0.35 * cleanliness.fillna(0.0)
        + 0.25 * sigmoid(1.0 - vol_ratio, k=3.0)
    )
    return pd.DataFrame(
        {
            f"slow_grind_er_{window}": er,
            f"slow_grind_cleanliness_{window}": cleanliness,
            f"slow_grind_vol_ratio_{window}": vol_ratio,
            "slow_grind_score": score,
        },
        index=frame.index,
    )
