from __future__ import annotations

import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.indicators.ema import ema
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def pullback_metrics(
    data: FrameLike,
    *,
    ema_period: int = 25,
    peak_window: int = 24,
    atr_period: int = 14,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    close = frame["close"].astype(float)
    ema_series = ema(frame, period=ema_period, dataset=dataset)
    peak = frame.groupby("symbol", sort=False)["close"].transform(
        lambda values: values.astype(float).rolling(peak_window, min_periods=max(2, peak_window // 2)).max()
    )
    atr_series = atr(frame, period=atr_period, dataset=dataset)
    pullback_from_peak = peak - close
    return pd.DataFrame(
        {
            f"pullback_to_ema_{ema_period}": pd.Series(
                safe_divide((close - ema_series).to_numpy(dtype=float), atr_series.to_numpy(dtype=float)),
                index=frame.index,
            ),
            f"pullback_from_peak_atr_{peak_window}": pd.Series(
                safe_divide(pullback_from_peak.to_numpy(dtype=float), atr_series.to_numpy(dtype=float)),
                index=frame.index,
            ),
        },
        index=frame.index,
    )
