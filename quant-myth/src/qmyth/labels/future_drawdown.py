from __future__ import annotations

import numpy as np
import pandas as pd

from qmyth.utils.frame import FrameLike, concat_frames_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def future_drawdown(
    data: FrameLike,
    *,
    horizon: int,
    price_column: str = "close",
    low_column: str = "low",
    dataset: str = "klines",
) -> pd.DataFrame:
    if horizon <= 0:
        raise ValueError("horizon must be > 0")
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(group: pd.DataFrame) -> pd.DataFrame:
        base = group[price_column].astype(float).to_numpy(dtype=float)
        lows = group[low_column].astype(float).to_numpy(dtype=float)
        raw = np.full(len(group), np.nan, dtype=float)
        pct = np.full(len(group), np.nan, dtype=float)
        for idx in range(len(group) - horizon):
            future_low = float(lows[idx + 1 : idx + horizon + 1].min())
            raw[idx] = future_low - float(base[idx])
            pct[idx] = float(safe_divide(np.asarray([raw[idx]]), np.asarray([base[idx]]))[0])
        return pd.DataFrame(
            {
                f"future_drawdown_{horizon}": raw,
                f"future_drawdown_pct_{horizon}": pct,
            },
            index=group.index,
        )

    return concat_frames_by_symbol(frame, _compute)
