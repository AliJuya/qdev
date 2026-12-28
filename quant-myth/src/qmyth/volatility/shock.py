from __future__ import annotations

import pandas as pd

from qmyth.path.returns import simple_return
from qmyth.utils.frame import FrameLike, concat_series_by_symbol, ensure_pandas_frame
from qmyth.utils.numeric import rolling_zscore, safe_divide


def shock_features(
    data: FrameLike,
    *,
    window: int = 24,
    dataset: str = "klines",
    epsilon: float = 1e-12,
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    returns = simple_return(frame, periods=1, dataset=dataset)
    gap = concat_series_by_symbol(
        frame,
        lambda group: pd.Series(
            safe_divide(
                (group["open"].astype(float) - group["close"].astype(float).shift(1)).to_numpy(dtype=float),
                group["close"].astype(float).shift(1).abs().clip(lower=epsilon).to_numpy(dtype=float),
            ),
            index=group.index,
        )
    )
    range_pct = pd.Series(
        safe_divide(
            (frame["high"].astype(float) - frame["low"].astype(float)).to_numpy(dtype=float),
            frame["close"].astype(float).abs().clip(lower=epsilon).to_numpy(dtype=float),
        ),
        index=frame.index,
    )
    return pd.DataFrame(
        {
            f"return_shock_z_{window}": frame.assign(_ret=returns).groupby("symbol", sort=False)["_ret"].transform(
                lambda values: rolling_zscore(values.astype(float), window)
            ),
            f"gap_shock_z_{window}": frame.assign(_gap=gap).groupby("symbol", sort=False)["_gap"].transform(
                lambda values: rolling_zscore(values.astype(float), window)
            ),
            f"range_shock_z_{window}": frame.assign(_range=range_pct).groupby("symbol", sort=False)["_range"].transform(
                lambda values: rolling_zscore(values.astype(float), window)
            ),
        },
        index=frame.index,
    )
