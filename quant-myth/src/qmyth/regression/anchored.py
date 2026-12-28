from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.utils.frame import FrameLike, concat_frames_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def anchored_ols(
    data: FrameLike,
    *,
    column: str = "close",
    min_periods: int = 7,
    normalize: str | None = None,
    atr_period: int = 14,
    dataset: str = "klines",
) -> pd.DataFrame:
    if min_periods < 2:
        raise ValueError("min_periods must be >= 2")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.DataFrame:
        y = group[column].astype(float).to_numpy(dtype=float)
        n = len(y)
        x = np.arange(n, dtype=float)
        sx = np.cumsum(x)
        sy = np.cumsum(y)
        sxx = np.cumsum(x * x)
        syy = np.cumsum(y * y)
        sxy = np.cumsum(x * y)

        slope = np.full(n, np.nan, dtype=float)
        intercept = np.full(n, np.nan, dtype=float)
        r2 = np.full(n, np.nan, dtype=float)

        for idx in range(min_periods - 1, n):
            count = float(idx + 1)
            ss_xx = (count * sxx[idx]) - (sx[idx] * sx[idx])
            ss_xy = (count * sxy[idx]) - (sx[idx] * sy[idx])
            ss_yy = (count * syy[idx]) - (sy[idx] * sy[idx])
            if ss_xx == 0.0:
                continue
            slope[idx] = ss_xy / ss_xx
            intercept[idx] = (sy[idx] - (slope[idx] * sx[idx])) / count
            if ss_yy == 0.0:
                r2[idx] = 1.0
            else:
                corr_sq = (ss_xy * ss_xy) / (ss_xx * ss_yy)
                r2[idx] = float(max(0.0, min(1.0, corr_sq)))

        return pd.DataFrame(
            {
                "anchored_slope": slope,
                "anchored_intercept": intercept,
                "anchored_r2": r2,
            },
            index=group.index,
        )

    result = concat_frames_by_symbol(frame, _compute)
    if normalize is None:
        return result
    if normalize != "atr":
        raise ValueError("normalize must be None or 'atr'")
    atr_series = atr(frame, period=atr_period, dataset=dataset)
    result["anchored_slope_atr"] = pd.Series(
        safe_divide(result["anchored_slope"].to_numpy(dtype=float), atr_series.to_numpy(dtype=float)),
        index=result.index,
    )
    return result
