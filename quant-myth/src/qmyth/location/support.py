from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def support_levels(
    data: FrameLike,
    *,
    window: int = 72,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame["close"].astype(float)
    support = frame.groupby("symbol", sort=False)["low"].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(2, window // 2)).min()
    )
    distance = close - support
    return pd.DataFrame(
        {
            f"rolling_support_{window}": support,
            f"distance_to_support_{window}": distance,
            f"distance_to_support_pct_{window}": pd.Series(
                safe_divide(distance.to_numpy(dtype=float), close.abs().replace(0.0, pd.NA).to_numpy(dtype=float)),
                index=frame.index,
            ),
        },
        index=frame.index,
    )
