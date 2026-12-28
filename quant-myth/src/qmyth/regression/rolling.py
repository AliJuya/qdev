from __future__ import annotations

import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.regression.ols import ols_fit
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def rolling_ols(
    data: FrameLike,
    *,
    window: int,
    column: str = "close",
    min_periods: int | None = None,
    normalize: str | None = None,
    atr_period: int = 14,
    dataset: str = "klines",
) -> pd.DataFrame:
    if window <= 1:
        raise ValueError("window must be > 1")
    frame = ensure_pandas_frame(data, dataset=dataset)
    resolved_min_periods = max(2, window // 2) if min_periods is None else min_periods

    def _rolling_metric(values: pd.Series, metric: str) -> pd.Series:
        return values.astype(float).rolling(window, min_periods=resolved_min_periods).apply(
            lambda raw: ols_fit(raw)[metric],
            raw=True,
        )

    slope = frame.groupby("symbol", sort=False)[column].transform(lambda values: _rolling_metric(values, "slope"))
    intercept = frame.groupby("symbol", sort=False)[column].transform(lambda values: _rolling_metric(values, "intercept"))
    r2 = frame.groupby("symbol", sort=False)[column].transform(lambda values: _rolling_metric(values, "r2"))

    result = pd.DataFrame(
        {
            f"rolling_slope_{window}": slope,
            f"rolling_intercept_{window}": intercept,
            f"rolling_r2_{window}": r2,
        },
        index=frame.index,
    )
    if normalize is None:
        return result
    if normalize != "atr":
        raise ValueError("normalize must be None or 'atr'")
    atr_series = atr(frame, period=atr_period, dataset=dataset)
    result[f"rolling_slope_atr_{window}"] = pd.Series(
        safe_divide(slope.to_numpy(dtype=float), atr_series.to_numpy(dtype=float)),
        index=frame.index,
    )
    return result
