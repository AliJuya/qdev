from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def bar_vwap(
    data: FrameLike,
    *,
    quote_volume_column: str = "quote_volume",
    volume_column: str = "volume",
    dataset: str = "klines",
    output: str = "bar_vwap",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = pd.Series(
        safe_divide(
            frame[quote_volume_column].to_numpy(dtype=float),
            frame[volume_column].to_numpy(dtype=float),
        ),
        index=frame.index,
        name=output,
    )
    return series


def rolling_vwap(
    data: FrameLike,
    *,
    period: int,
    quote_volume_column: str = "quote_volume",
    volume_column: str = "volume",
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if period <= 0:
        raise ValueError("period must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.Series:
        quote_sum = group[quote_volume_column].astype(float).rolling(period, min_periods=max(2, period // 2)).sum()
        volume_sum = group[volume_column].astype(float).rolling(period, min_periods=max(2, period // 2)).sum()
        return pd.Series(safe_divide(quote_sum.to_numpy(dtype=float), volume_sum.to_numpy(dtype=float)), index=group.index)

    series = concat_series_by_symbol(frame, _compute)
    series.name = output or f"rolling_vwap_{period}"
    return series


def cumulative_vwap(
    data: FrameLike,
    *,
    quote_volume_column: str = "quote_volume",
    volume_column: str = "volume",
    dataset: str = "klines",
    output: str = "cumulative_vwap",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.Series:
        quote_sum = group[quote_volume_column].astype(float).cumsum()
        volume_sum = group[volume_column].astype(float).cumsum()
        return pd.Series(safe_divide(quote_sum.to_numpy(dtype=float), volume_sum.to_numpy(dtype=float)), index=group.index)

    series = concat_series_by_symbol(frame, _compute)
    series.name = output
    return series
