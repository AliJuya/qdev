from __future__ import annotations

import pandas as pd

from qmyth.indicators.atr import atr
from qmyth.indicators.ema import ema_many
from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def ema_structure(
    data: FrameLike,
    *,
    fast: int = 7,
    mid: int = 25,
    slow: int = 50,
    atr_period: int = 14,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    emas = ema_many(frame, periods=(fast, mid, slow), dataset=dataset)
    fast_col = f"ema_{fast}"
    mid_col = f"ema_{mid}"
    slow_col = f"ema_{slow}"
    atr_series = atr(frame, period=atr_period, dataset=dataset)
    separation = pd.Series(
        safe_divide(
            (pd.Series(emas[fast_col] - emas[mid_col]).clip(lower=0.0) + pd.Series(emas[mid_col] - emas[slow_col]).clip(lower=0.0)).to_numpy(dtype=float),
            atr_series.to_numpy(dtype=float),
        ),
        index=frame.index,
    )
    return pd.DataFrame(
        {
            fast_col: emas[fast_col],
            mid_col: emas[mid_col],
            slow_col: emas[slow_col],
            "ema_fast_above_mid": (emas[fast_col] > emas[mid_col]).astype(float),
            "ema_mid_above_slow": (emas[mid_col] > emas[slow_col]).astype(float),
            "ema_bull_stack": ((emas[fast_col] > emas[mid_col]) & (emas[mid_col] > emas[slow_col])).astype(float),
            "ema_separation_atr": separation,
        },
        index=frame.index,
    )
