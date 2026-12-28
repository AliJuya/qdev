from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, concat_frames_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def drawdown_metrics(
    data: FrameLike,
    *,
    column: str = "close",
    window: int | None = None,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)

    def _compute(values: pd.Series) -> pd.DataFrame:
        close = values.astype(float)
        if window is None:
            peak = close.cummax()
        else:
            peak = close.rolling(window, min_periods=max(2, window // 2)).max()
        current = peak - close
        current_pct = pd.Series(safe_divide(current.to_numpy(dtype=float), peak.abs().to_numpy(dtype=float)), index=values.index)
        max_dd = current.cummax() if window is None else current.rolling(window, min_periods=max(2, window // 2)).max()
        return pd.DataFrame(
            {
                "drawdown": current,
                "drawdown_pct": current_pct,
                "max_drawdown": max_dd,
            },
            index=values.index,
        )

    return concat_frames_by_symbol(frame.loc[:, ["symbol", column]], lambda group: _compute(group[column]))
