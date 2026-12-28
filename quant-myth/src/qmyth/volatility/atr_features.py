from __future__ import annotations

import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import rolling_zscore


def atr_features(
    data: FrameLike,
    *,
    period: int = 14,
    z_window: int = 72,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    atr_abs = atr(frame, period=period, dataset=dataset)
    atr_pct = atr(frame, period=period, normalize_by="close", dataset=dataset)
    atr_z = frame.assign(_atr=atr_abs).groupby("symbol", sort=False)["_atr"].transform(
        lambda values: rolling_zscore(values, z_window)
    )
    return pd.DataFrame(
        {
            f"atr_{period}": atr_abs,
            f"atr_{period}_pct": atr_pct,
            f"atr_{period}_z_{z_window}": atr_z,
        },
        index=frame.index,
    )
