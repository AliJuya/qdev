from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame


def bearish_anchor_candidates(
    data: FrameLike,
    *,
    lookback: int = 12,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if lookback <= 0:
        raise ValueError("lookback must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.Series:
        open_ = group["open"].astype(float).to_numpy(dtype=float)
        close = group["close"].astype(float).to_numpy(dtype=float)
        candidates = np.zeros(len(group), dtype=float)
        for idx in range(len(group)):
            if not close[idx] < open_[idx]:
                continue
            left = max(0, idx - lookback + 1)
            bearish_closes = [float(close[pos]) for pos in range(left, idx + 1) if close[pos] < open_[pos]]
            if bearish_closes and float(close[idx]) == min(bearish_closes):
                candidates[idx] = 1.0
        return pd.Series(candidates, index=group.index)

    series = concat_series_by_symbol(frame, _compute)
    series.name = output or f"bearish_anchor_{lookback}"
    return series
