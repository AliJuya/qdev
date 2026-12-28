from __future__ import annotations

import pandas as pd

from qmyth.candles.location import location_features
from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame


def bar_quality(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    location = location_features(frame, dataset=dataset)
    series = (0.6 * location["close_near_high"]) + (0.4 * location["low_near_open"])
    series.name = "bar_quality"
    return series


def body_non_overlap(
    data: FrameLike,
    *,
    dataset: str = "klines",
    epsilon: float = 1e-12,
    window: int | None = None,
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.Series:
        open_ = group["open"].astype(float)
        close = group["close"].astype(float)
        body_high = pd.concat([open_, close], axis=1).max(axis=1).to_numpy(dtype=float)
        body_low = pd.concat([open_, close], axis=1).min(axis=1).to_numpy(dtype=float)
        scores = [1.0]
        for idx in range(1, len(group)):
            overlap = max(
                0.0,
                min(float(body_high[idx]), float(body_high[idx - 1])) - max(float(body_low[idx]), float(body_low[idx - 1])),
            )
            span = max(float(body_high[idx]), float(body_high[idx - 1])) - min(float(body_low[idx]), float(body_low[idx - 1])) + epsilon
            scores.append(1.0 - (overlap / span))
        series = pd.Series(scores, index=group.index, dtype=float)
        if window is not None:
            series = series.rolling(window, min_periods=max(2, window // 2)).mean()
        return series

    series = concat_series_by_symbol(frame, _compute)
    series.name = "body_non_overlap" if window is None else f"body_non_overlap_{window}"
    return series
