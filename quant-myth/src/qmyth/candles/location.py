from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def location_features(
    data: FrameLike,
    *,
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    open_ = frame["open"].astype(float)
    close = frame["close"].astype(float)
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    bar_range = (high - low).clip(lower=epsilon)
    close_location = pd.Series(safe_divide((close - low).to_numpy(dtype=float), bar_range.to_numpy(dtype=float)), index=frame.index)
    open_location = pd.Series(safe_divide((open_ - low).to_numpy(dtype=float), bar_range.to_numpy(dtype=float)), index=frame.index)
    return pd.DataFrame(
        {
            "close_location_in_bar": close_location,
            "open_location_in_bar": open_location,
            "close_near_high": close_location,
            "close_near_low": 1.0 - close_location,
            "low_near_open": 1.0 - open_location,
        },
        index=frame.index,
    )
