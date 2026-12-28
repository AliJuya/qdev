from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def body_features(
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
    bar_range = (high - low).clip(lower=epsilon)
    body = close - open_
    abs_body = body.abs()
    body_ratio = pd.Series(safe_divide(abs_body.to_numpy(dtype=float), bar_range.to_numpy(dtype=float)), index=frame.index)
    body_pct_close = pd.Series(safe_divide(body.to_numpy(dtype=float), close.abs().clip(lower=epsilon).to_numpy(dtype=float)), index=frame.index)
    return pd.DataFrame(
        {
            "body": body,
            "abs_body": abs_body,
            "body_ratio": body_ratio,
            "body_pct_close": body_pct_close,
            "bull_body": body.clip(lower=0.0),
            "bear_body": (-body).clip(lower=0.0),
            "is_bull_body": (body > 0.0).astype(float),
            "is_bear_body": (body < 0.0).astype(float),
        },
        index=frame.index,
    )


def rolling_body_metrics(
    data: FrameLike,
    *,
    window: int,
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    if window <= 1:
        raise ValueError("window must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)
    body_frame = body_features(frame, dataset=dataset, epsilon=epsilon)
    abs_body = body_frame["abs_body"]
    body = body_frame["body"]

    bull_share = concat_series_by_symbol(
        frame.assign(_bull=body_frame["bull_body"], _abs=abs_body),
        lambda group: group["_bull"].rolling(window, min_periods=max(2, window // 2)).sum()
        / group["_abs"].rolling(window, min_periods=max(2, window // 2)).sum().replace(0.0, pd.NA),
    )
    bear_share = concat_series_by_symbol(
        frame.assign(_bear=body_frame["bear_body"], _abs=abs_body),
        lambda group: group["_bear"].rolling(window, min_periods=max(2, window // 2)).sum()
        / group["_abs"].rolling(window, min_periods=max(2, window // 2)).sum().replace(0.0, pd.NA),
    )
    body_dom = concat_series_by_symbol(
        frame.assign(_body=body, _abs=abs_body),
        lambda group: group["_body"].rolling(window, min_periods=max(2, window // 2)).sum()
        / group["_abs"].rolling(window, min_periods=max(2, window // 2)).sum().replace(0.0, pd.NA),
    )

    return pd.DataFrame(
        {
            f"body_dom_{window}": body_dom,
            f"bull_body_share_{window}": bull_share,
            f"bear_body_share_{window}": bear_share,
        },
        index=frame.index,
    )
