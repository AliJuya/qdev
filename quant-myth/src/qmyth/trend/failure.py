from __future__ import annotations

import pandas as pd

from qmyth.candles.wick import rolling_tail_burden, wick_features
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def failure_metrics(
    data: FrameLike,
    *,
    window: int = 12,
    dataset: str = "klines",
    lower_tail_threshold: float = 0.5,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    bearish = (frame["close"].astype(float) < frame["open"].astype(float)).astype(float)
    bearish_share = frame.assign(_bear=bearish).groupby("symbol", sort=False)["_bear"].transform(
        lambda values: values.rolling(window, min_periods=max(2, window // 2)).mean()
    )
    upper_wick = frame.assign(_uw=wick_features(frame, dataset=dataset)["upper_wick_ratio"]).groupby("symbol", sort=False)["_uw"].transform(
        lambda values: values.rolling(window, min_periods=max(2, window // 2)).mean()
    )
    tails = rolling_tail_burden(frame, window=window, threshold=lower_tail_threshold, dataset=dataset)
    failure_score = (0.35 * bearish_share) + (0.30 * upper_wick) + (0.35 * tails[f"lower_tail_burden_{window}"])
    return pd.DataFrame(
        {
            f"failure_bearish_share_{window}": bearish_share,
            f"failure_upper_wick_{window}": upper_wick,
            f"lower_tail_burden_{window}": tails[f"lower_tail_burden_{window}"],
            f"lower_tail_large_count_{window}": tails[f"lower_tail_large_count_{window}"],
            f"failure_score_{window}": failure_score,
        },
        index=frame.index,
    )
