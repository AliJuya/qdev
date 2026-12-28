from __future__ import annotations

import pandas as pd

from qmyth.path.returns import log_return
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def realized_volatility(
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
    returns = log_return(frame, periods=1, column=column, dataset=dataset)
    series = frame.assign(_ret=returns).groupby("symbol", sort=False)["_ret"].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(2, window // 2)).std()
    )
    series.name = output or f"rv_{window}"
    return series
