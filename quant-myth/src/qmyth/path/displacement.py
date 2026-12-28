from __future__ import annotations

import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def displacement(
    data: FrameLike,
    *,
    window: int,
    column: str = "close",
    normalize: str | None = None,
    atr_period: int = 14,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if window <= 1:
        raise ValueError("window must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)
    raw = frame.groupby("symbol", sort=False)[column].transform(lambda values: values.astype(float) - values.astype(float).shift(window - 1))

    if normalize is None:
        series = raw
    elif normalize == "pct":
        base = frame.groupby("symbol", sort=False)[column].transform(lambda values: values.astype(float).shift(window - 1).abs())
        series = pd.Series(safe_divide(raw.to_numpy(dtype=float), base.to_numpy(dtype=float)), index=frame.index)
    elif normalize == "atr":
        atr_series = atr(frame, period=atr_period, dataset=dataset)
        series = pd.Series(safe_divide(raw.to_numpy(dtype=float), atr_series.to_numpy(dtype=float)), index=frame.index)
    else:
        raise ValueError("normalize must be one of {None, 'pct', 'atr'}")

    suffix = "" if normalize is None else f"_{normalize}"
    series.name = output or f"displacement_{window}{suffix}"
    return series
