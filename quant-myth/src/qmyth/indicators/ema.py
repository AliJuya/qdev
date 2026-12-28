from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def ema(
    data: FrameLike,
    *,
    period: int,
    column: str = "close",
    min_periods: int = 1,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if period <= 0:
        raise ValueError("period must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = (
        frame.groupby("symbol", sort=False)[column]
        .transform(lambda values: values.astype(float).ewm(span=period, adjust=False, min_periods=min_periods).mean())
    )
    series.name = output or f"ema_{period}"
    return series


def ema_many(
    data: FrameLike,
    *,
    periods: tuple[int, ...] | list[int],
    column: str = "close",
    min_periods: int = 1,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    return pd.DataFrame(
        {
            f"ema_{period}": ema(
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
