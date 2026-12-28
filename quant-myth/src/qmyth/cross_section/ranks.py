from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def rank_by_timestamp(
    data: FrameLike,
    *,
    column: str,
    ascending: bool = False,
    pct: bool = True,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    time_column = "open_time" if dataset == "klines" else "transact_time"
    series = frame.groupby(time_column, sort=False)[column].rank(ascending=ascending, pct=pct, method="average")
    series.name = output or f"{column}_rank"
    return series
