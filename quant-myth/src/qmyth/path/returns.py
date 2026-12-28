from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def simple_return(
    data: FrameLike,
    *,
    periods: int = 1,
    column: str = "close",
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    if periods <= 0:
        raise ValueError("periods must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = frame.groupby("symbol", sort=False)[column].transform(lambda values: values.astype(float).pct_change(periods))
    series.name = output or f"ret_{periods}"
    return series


def log_return(
    data: FrameLike,
    *,
    periods: int = 1,
    column: str = "close",
    dataset: str = "klines",
    output: str | None = None,
    epsilon: float = 1e-12,
) -> pd.Series:
    if periods <= 0:
        raise ValueError("periods must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = frame.groupby("symbol", sort=False)[column].transform(
        lambda values: np.log(values.astype(float).clip(lower=epsilon)).diff(periods)
    )
    series.name = output or f"log_ret_{periods}"
    return series


def return_frame(
    data: FrameLike,
    *,
    periods: tuple[int, ...] | list[int] = (1, 3, 6, 12, 24),
    column: str = "close",
    kind: str = "log",
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    builder = log_return if kind == "log" else simple_return
    return pd.DataFrame(
        {
            f"{'log_' if kind == 'log' else ''}ret_{period}": builder(
                frame,
                periods=period,
                column=column,
                dataset=dataset,
            )
            for period in periods
        },
        index=frame.index,
    )
