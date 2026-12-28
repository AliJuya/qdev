from __future__ import annotations

import pandas as pd

from qmyth.flow.pressure import pressure_features
from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def dpr(
    data: FrameLike,
    *,
    window: int = 6,
    dataset: str = "klines",
    output: str | None = None,
) -> pd.Series:
    frame = ensure_pandas_frame(data, dataset=dataset)
    delta = pressure_features(frame, short_window=window, dataset=dataset)["aggressive_quote_delta"]
    series = concat_series_by_symbol(
        frame.assign(_delta=delta),
        lambda group: pd.Series(
            safe_divide(
                group["_delta"].clip(lower=0.0).rolling(window, min_periods=max(2, window // 2)).sum().to_numpy(dtype=float),
                group["_delta"].abs().rolling(window, min_periods=max(2, window // 2)).sum().to_numpy(dtype=float),
                fill_value=0.5,
            ),
            index=group.index,
        )
    )
    series.name = output or f"dpr_{window}"
    return series
