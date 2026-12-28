from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def future_return(
    data: FrameLike,
    *,
    horizon: int,
    column: str = "close",
    mode: str = "simple",
    normalize: str | None = None,
    atr_period: int = 14,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if horizon <= 0:
        raise ValueError("horizon must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame[column].astype(float)
    future_close = frame.groupby("symbol", sort=False)[column].transform(lambda values: values.astype(float).shift(-horizon))
    if mode == "simple":
        raw = pd.Series(safe_divide((future_close - close).to_numpy(dtype=float), close.abs().replace(0.0, pd.NA).to_numpy(dtype=float)), index=frame.index)
    elif mode == "log":
        raw = np.log(future_close) - np.log(close)
    else:
        raise ValueError("mode must be one of {'simple', 'log'}")

    if normalize is None:
        series = raw
    elif normalize == "atr":
        atr_series = atr(frame, period=atr_period, dataset=dataset)
        series = pd.Series(safe_divide((future_close - close).to_numpy(dtype=float), atr_series.to_numpy(dtype=float)), index=frame.index)
    else:
        raise ValueError("normalize must be None or 'atr'")
    series.name = output or f"future_return_{horizon}"
    return series
