from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def efficiency_ratio(
    data: FrameLike,
    *,
    window: int,
    column: str = "close",
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if window <= 1:
        raise ValueError("window must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(values: pd.Series) -> pd.Series:
        close = values.astype(float)
        numerator = (close - close.shift(window - 1)).abs()
        denominator = close.diff().abs().rolling(window - 1, min_periods=max(2, (window - 1) // 2)).sum()
        return pd.Series(safe_divide(numerator.to_numpy(dtype=float), denominator.to_numpy(dtype=float)), index=values.index)

    series = frame.groupby("symbol", sort=False)[column].transform(_compute)
    series.name = output or f"er_{window}"
    return series
