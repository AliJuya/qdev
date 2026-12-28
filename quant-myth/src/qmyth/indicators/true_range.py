from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame


def true_range(
    data: FrameLike,
    *,
    high_column: str = "high",
    low_column: str = "low",
    close_column: str = "close",
    dataset: str = "klines",
    output: str = "true_range",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.Series:
        high = group[high_column].astype(float)
        low = group[low_column].astype(float)
        close = group[close_column].astype(float)
        prev_close = close.shift(1).fillna(close.iloc[0])
        values = np.maximum.reduce(
            [
                (high - low).to_numpy(dtype=float),
                (high - prev_close).abs().to_numpy(dtype=float),
                (low - prev_close).abs().to_numpy(dtype=float),
            ]
        )
        return pd.Series(values, index=group.index)

    series = concat_series_by_symbol(frame, _compute)
    series.name = output
    return series
