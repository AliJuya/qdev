from __future__ import annotations

import pandas as pd

from qmyth.regression.anchored import anchored_ols
from qmyth.regression.rolling import rolling_ols
from qmyth.utils.frame import FrameLike


def slope(
    data: FrameLike,
    *,
    window: int | None = None,
    column: str = "close",
    mode: str = "rolling",
    normalize: str | None = None,
    dataset: str = "klines",
) -> pd.Series:
    if mode == "rolling":
        if window is None:
            raise ValueError("window is required for rolling slope")
        return rolling_ols(
            data,
            window=window,
            column=column,
            normalize=normalize,
            dataset=dataset,
        )[f"rolling_slope_{window}" if normalize is None else f"rolling_slope_atr_{window}"]
    if mode == "anchored":
        return anchored_ols(
            data,
            column=column,
            normalize=normalize,
            dataset=dataset,
        )["anchored_slope" if normalize is None else "anchored_slope_atr"]
    raise ValueError("mode must be one of {'rolling', 'anchored'}")
