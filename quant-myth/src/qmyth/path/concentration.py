from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_frames_by_symbol, ensure_pandas_frame


def move_concentration(
    data: FrameLike,
    *,
    window: int,
    column: str = "close",
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    if window <= 1:
        raise ValueError("window must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.DataFrame:
        close = group[column].astype(float).to_numpy(dtype=float)
        top_one = np.full(len(close), np.nan, dtype=float)
        top_two = np.full(len(close), np.nan, dtype=float)

        for idx in range(window - 1, len(close)):
            window_close = close[idx - window + 1 : idx + 1]
            positive_advances = np.maximum(np.diff(window_close), 0.0)
            positive_total = float(positive_advances.sum())
            if positive_total <= epsilon:
                top_one[idx] = 1.0
                top_two[idx] = 1.0
                continue
            sorted_advances = np.sort(positive_advances)[::-1]
            top_one[idx] = float(sorted_advances[0] / (positive_total + epsilon))
            top_two[idx] = float(sorted_advances[:2].sum() / (positive_total + epsilon))

        return pd.DataFrame(
            {
                f"move_concentration_top1_{window}": top_one,
                f"move_concentration_top2_{window}": top_two,
            },
            index=group.index,
        )

    return concat_frames_by_symbol(frame, _compute)
