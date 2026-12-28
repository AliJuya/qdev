from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import rolling_zscore, safe_divide


def participation_features(
    data: FrameLike,
    *,
    window: int = 24,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    quote_volume = frame["quote_volume"].astype(float)
    trades = frame["count"].astype(float)
    volume = frame["volume"].astype(float)
    avg_trade_size = pd.Series(safe_divide(quote_volume.to_numpy(dtype=float), trades.clip(lower=1.0).to_numpy(dtype=float)), index=frame.index)
    vol_z = frame.assign(_volume=volume).groupby("symbol", sort=False)["_volume"].transform(lambda values: rolling_zscore(values.astype(float), window))
    trades_z = frame.assign(_count=trades).groupby("symbol", sort=False)["_count"].transform(lambda values: rolling_zscore(values.astype(float), window))
    avg_trade_size_z = frame.assign(_ats=avg_trade_size).groupby("symbol", sort=False)["_ats"].transform(lambda values: rolling_zscore(values.astype(float), window))
    return pd.DataFrame(
        {
            "avg_trade_size": avg_trade_size,
            f"trade_size_z_{window}": avg_trade_size_z,
            f"trades_z_{window}": trades_z,
            f"trades_minus_volume_z_{window}": trades_z - vol_z,
        },
        index=frame.index,
    )
