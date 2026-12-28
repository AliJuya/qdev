from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import consecutive_true


def consecutive_green(
    data: FrameLike,
    *,
    open_column: str = "open",
    close_column: str = "close",
    dataset: str = "klines",
    output: str = "consecutive_green",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = concat_series_by_symbol(
        frame,
        lambda group: pd.Series(
            consecutive_true(group[close_column].astype(float) > group[open_column].astype(float)).to_numpy(),
            index=group.index,
        )
    )
    series.name = output
    return series


def consecutive_red(
    data: FrameLike,
    *,
    open_column: str = "open",
    close_column: str = "close",
    dataset: str = "klines",
    output: str = "consecutive_red",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = concat_series_by_symbol(
        frame,
        lambda group: pd.Series(
            consecutive_true(group[close_column].astype(float) < group[open_column].astype(float)).to_numpy(),
            index=group.index,
        )
    )
    series.name = output
    return series


def consecutive_up(
    data: FrameLike,
    *,
    column: str = "close",
    dataset: str = "klines",
    output: str = "consecutive_up",
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    series = concat_series_by_symbol(
        frame,
        lambda group: pd.Series(
            consecutive_true(group[column].astype(float).diff().fillna(0.0) > 0.0).to_numpy(),
            index=group.index,
        )
    )
    series.name = output
    return series
