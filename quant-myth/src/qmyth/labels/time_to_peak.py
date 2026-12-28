from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame


def time_to_future_peak(
    data: FrameLike,
    *,
    horizon: int,
    high_column: str = "high",
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if horizon <= 0:
        raise ValueError("horizon must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.Series:
        highs = group[high_column].astype(float).to_numpy(dtype=float)
        output_values = np.full(len(group), np.nan, dtype=float)
        for idx in range(len(group) - horizon):
            future_window = highs[idx + 1 : idx + horizon + 1]
            if future_window.size == 0:
                continue
            output_values[idx] = float(np.argmax(future_window) + 1)
        return pd.Series(output_values, index=group.index)

    series = concat_series_by_symbol(frame, _compute)
    series.name = output or f"time_to_peak_{horizon}"
    return series
