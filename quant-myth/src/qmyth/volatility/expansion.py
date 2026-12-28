from __future__ import annotations

import pandas as pd

from qmyth.indicators.true_range import true_range
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import rolling_zscore, safe_divide


def expansion_features(
    data: FrameLike,
    *,
    window: int = 24,
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame["close"].astype(float)
    tr = true_range(frame, dataset=dataset)
    tr_pct = pd.Series(safe_divide(tr.to_numpy(dtype=float), close.abs().clip(lower=epsilon).to_numpy(dtype=float)), index=frame.index)
    range_expansion_z = frame.assign(_tr_pct=tr_pct).groupby("symbol", sort=False)["_tr_pct"].transform(
        lambda values: rolling_zscore(values.astype(float), window)
    )
    breakout_high = frame.groupby("symbol", sort=False)["high"].transform(
        lambda values: values.astype(float).shift(1).rolling(window, min_periods=max(2, window // 2)).max()
    )
    breakout_low = frame.groupby("symbol", sort=False)["low"].transform(
        lambda values: values.astype(float).shift(1).rolling(window, min_periods=max(2, window // 2)).min()
    )
    return pd.DataFrame(
        {
            f"true_range_pct": tr_pct,
            f"range_expansion_z_{window}": range_expansion_z,
            f"breakout_high_{window}": (close > breakout_high).astype(float),
            f"breakout_low_{window}": (close < breakout_low).astype(float),
        },
        index=frame.index,
    )
