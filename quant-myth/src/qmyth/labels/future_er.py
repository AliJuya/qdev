from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def future_efficiency_ratio(
    data: FrameLike,
    *,
    horizon: int,
    column: str = "close",
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if horizon <= 1:
        raise ValueError("horizon must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(values: pd.Series) -> pd.Series:
        close = values.astype(float).reset_index(drop=True)
        numerator = (close.shift(-horizon + 1) - close).abs()
        denominator = close.diff().abs().rolling(horizon - 1, min_periods=horizon - 1).sum().shift(-(horizon - 1))
        return pd.Series(safe_divide(numerator.to_numpy(dtype=float), denominator.to_numpy(dtype=float)), index=values.index)

    series = frame.groupby("symbol", sort=False)[column].transform(_compute)
    series.name = output or f"future_er_{horizon}"
    return series
