from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import rolling_zscore as _rolling_zscore


def rolling_zscore(
    data: FrameLike,
    *,
    column: str,
    window: int,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = frame.groupby("symbol", sort=False)[column].transform(lambda values: _rolling_zscore(values.astype(float), window))
    series.name = output or f"{column}_z_{window}"
    return series
