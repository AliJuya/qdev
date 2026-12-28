from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def wick_features(
    data: FrameLike,
    *,
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    open_ = frame["open"].astype(float)
    close = frame["close"].astype(float)
    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    body_high = pd.concat([open_, close], axis=1).max(axis=1)
    body_low = pd.concat([open_, close], axis=1).min(axis=1)
    bar_range = (high - low).clip(lower=epsilon)
    upper_wick = high - body_high
    lower_wick = body_low - low
    return pd.DataFrame(
        {
            "upper_wick": upper_wick,
            "lower_wick": lower_wick,
            "upper_wick_ratio": pd.Series(
                safe_divide(upper_wick.to_numpy(dtype=float), bar_range.to_numpy(dtype=float)),
                index=frame.index,
            ),
            "lower_wick_ratio": pd.Series(
                safe_divide(lower_wick.to_numpy(dtype=float), bar_range.to_numpy(dtype=float)),
                index=frame.index,
            ),
        },
        index=frame.index,
    )


def rolling_tail_burden(
    data: FrameLike,
    *,
    window: int,
    dataset: str = "klines",
    threshold: float = 0.5,
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    wick_frame = wick_features(frame, dataset=dataset, epsilon=epsilon)
    bar_range = (frame["high"].astype(float) - frame["low"].astype(float)).clip(lower=epsilon)
    lower_tail_burden = concat_series_by_symbol(
        frame.assign(_lower=wick_frame["lower_wick"], _range=bar_range),
        lambda group: group["_lower"].rolling(window, min_periods=max(2, window // 2)).sum()
        / group["_range"].rolling(window, min_periods=max(2, window // 2)).sum().replace(0.0, pd.NA),
    )
    lower_tail_large_count = frame.assign(_ratio=wick_frame["lower_wick_ratio"]).groupby("symbol", sort=False)["_ratio"].transform(
        lambda values: values.ge(threshold).rolling(window, min_periods=max(2, window // 2)).sum()
    )
    return pd.DataFrame(
        {
            f"lower_tail_burden_{window}": lower_tail_burden,
            f"lower_tail_large_count_{window}": lower_tail_large_count,
        },
        index=frame.index,
    )
