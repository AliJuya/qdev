from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.path.efficiency import efficiency_ratio
from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def smoothness_metrics(
    data: FrameLike,
    *,
    window: int,
    column: str = "close",
    dataset: str = "klines",
) -> pd.DataFrame:
    if window <= 2:
        raise ValueError("window must be > 2")
    frame = ensure_pandas_frame(data, dataset=dataset)
    er = efficiency_ratio(frame, window=window, column=column, dataset=dataset)

    def _r2(values: pd.Series) -> float:
        y = values.to_numpy(dtype=float)
        x = np.arange(len(y), dtype=float)
        if len(y) < 2:
            return np.nan
        x_centered = x - x.mean()
        y_centered = y - y.mean()
        ss_xx = float(np.dot(x_centered, x_centered))
        if ss_xx == 0.0:
            return np.nan
        slope = float(np.dot(x_centered, y_centered) / ss_xx)
        intercept = float(y.mean() - (slope * x.mean()))
        fitted = intercept + (slope * x)
        ss_res = float(np.square(y - fitted).sum())
        ss_tot = float(np.square(y - y.mean()).sum())
        return 1.0 if ss_tot == 0.0 else max(0.0, min(1.0, 1.0 - (ss_res / ss_tot)))

    regression_r2 = frame.groupby("symbol", sort=False)[column].transform(
        lambda values: values.astype(float).rolling(window, min_periods=max(3, window // 2)).apply(_r2, raw=False)
    )
    smoothness = er * regression_r2
    return pd.DataFrame(
        {
            f"er_{window}": er,
            f"smoothness_r2_{window}": regression_r2,
            f"smoothness_score_{window}": smoothness,
        },
        index=frame.index,
    )
