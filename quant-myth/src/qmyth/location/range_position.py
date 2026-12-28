from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def range_position(
    data: FrameLike,
    *,
    window: int = 24,
    column: str = "close",
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame[column].astype(float)
    rolling_high = frame.groupby("symbol", sort=False)["high"].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(2, window // 2)).max()
    )
    rolling_low = frame.groupby("symbol", sort=False)["low"].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(2, window // 2)).min()
    )
    span = (rolling_high - rolling_low).replace(0.0, pd.NA)
    return pd.DataFrame(
        {
            f"pos_in_range_{window}": pd.Series(
                safe_divide((close - rolling_low).to_numpy(dtype=float), span.to_numpy(dtype=float)),
                index=frame.index,
            ),
            f"dist_from_high_{window}": 1.0 - pd.Series(
                safe_divide(close.to_numpy(dtype=float), rolling_high.to_numpy(dtype=float)),
                index=frame.index,
            ),
            f"dist_from_low_{window}": pd.Series(
                safe_divide((close - rolling_low).to_numpy(dtype=float), close.abs().replace(0.0, pd.NA).to_numpy(dtype=float)),
                index=frame.index,
            ),
        },
        index=frame.index,
    )
