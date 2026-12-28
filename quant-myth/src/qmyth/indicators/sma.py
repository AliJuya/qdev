from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def sma(
    data: FrameLike,
    *,
    period: int,
    column: str = "close",
    min_periods: int | None = None,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if period <= 0:
        raise ValueError("period must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    resolved_min_periods = period if min_periods is None else min_periods
    series = (
        frame.groupby("symbol", sort=False)[column]
        .transform(lambda values: values.astype(float).rolling(period, min_periods=resolved_min_periods).mean())
    )
    series.name = output or f"sma_{period}"
    return series


def sma_many(
    data: FrameLike,
    *,
    periods: tuple[int, ...] | list[int],
    column: str = "close",
    min_periods: int | None = None,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    return pd.DataFrame(
        {
            f"sma_{period}": sma(
                frame,
                period=period,
                column=column,
                min_periods=min_periods,
                dataset=dataset,
            )
            for period in periods
        },
        index=frame.index,
    )
