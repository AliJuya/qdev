from __future__ import annotations

import pandas as pd

from qmyth.cross_section.ranks import rank_by_timestamp
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def rank_velocity(
    data: FrameLike,
    *,
    column: str,
    lag: int = 1,
    ascending: bool = False,
    pct: bool = True,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    ranks = rank_by_timestamp(frame, column=column, ascending=ascending, pct=pct, dataset=dataset)
    velocity = frame.assign(_rank=ranks).groupby("symbol", sort=False)["_rank"].transform(lambda values: values.diff(lag))
    return pd.DataFrame(
        {
            f"{column}_rank": ranks,
            f"{column}_rank_velocity_{lag}": velocity,
        },
        index=frame.index,
    )
