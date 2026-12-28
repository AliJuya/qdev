from __future__ import annotations

import pandas as pd

from qmyth.path.returns import simple_return
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def equal_weight_basket(
    data: FrameLike,
    *,
    column: str = "close",
    return_window: int = 1,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    time_column = "open_time" if dataset == "klines" else "transact_time"
    returns = simple_return(frame, periods=return_window, column=column, dataset=dataset)
    basket_return = frame.assign(_ret=returns).groupby(time_column, sort=False)["_ret"].transform("mean")
    return pd.DataFrame(
        {
            f"basket_return_{return_window}": basket_return,
            f"excess_return_vs_basket_{return_window}": returns - basket_return,
        },
        index=frame.index,
    )
