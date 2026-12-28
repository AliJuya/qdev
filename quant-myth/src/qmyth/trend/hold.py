from __future__ import annotations

import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.indicators.ema import ema_many
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def hold_metrics(
    data: FrameLike,
    *,
    window: int = 12,
    ema_periods: tuple[int, int, int] = (7, 25, 50),
    atr_period: int = 14,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame["close"].astype(float)
    emas = ema_many(frame, periods=ema_periods, dataset=dataset)
    atr_series = atr(frame, period=atr_period, dataset=dataset)
    rolling_peak = frame.groupby("symbol", sort=False)["close"].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(2, window // 2)).max()
    )
    drawdown = rolling_peak - close
    hold_depth = 1.0 - pd.Series(
        safe_divide(drawdown.to_numpy(dtype=float), (2.0 * atr_series).to_numpy(dtype=float)),
        index=frame.index,
    ).clip(lower=0.0, upper=1.0)
    result = {
        f"hold_depth_{window}": hold_depth,
    }
    for period in ema_periods:
        ema_col = f"ema_{period}"
        result[f"hold_above_{ema_col}_{window}"] = frame.assign(_hold=(close >= emas[ema_col]).astype(float)).groupby("symbol", sort=False)["_hold"].transform(
            lambda values: values.rolling(window, min_periods=max(2, window // 2)).mean()
        )
    return pd.DataFrame(result, index=frame.index)
