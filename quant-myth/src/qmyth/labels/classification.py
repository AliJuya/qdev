from __future__ import annotations

import pandas as pd

from qmyth.labels.future_return import future_return
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def ternary_return_label(
    data: FrameLike,
    *,
    horizon: int,
    bull_threshold: float,
    bear_threshold: float,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    fwd = future_return(frame, horizon=horizon, dataset=dataset)
    series = pd.Series(0, index=frame.index, dtype="int64")
    series = series.mask(fwd >= bull_threshold, 1)
    series = series.mask(fwd <= bear_threshold, -1)
    series.name = output or f"ternary_return_label_{horizon}"
    return series
