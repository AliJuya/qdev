from __future__ import annotations

import pandas as pd

from qmyth.path.returns import simple_return
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def relative_strength(
    data: FrameLike,
    *,
    window: int = 12,
    column: str = "close",
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    time_column = "open_time" if dataset == "klines" else "transact_time"
    returns = simple_return(frame, periods=window, column=column, dataset=dataset)
    cross_mean = frame.assign(_ret=returns).groupby(time_column, sort=False)["_ret"].transform("mean")
    rel = returns - cross_mean
    return pd.DataFrame(
        {
            f"return_{window}": returns,
            f"cross_mean_return_{window}": cross_mean,
            f"relative_strength_{window}": rel,
        },
        index=frame.index,
    )
