from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame
from qmyth.utils.numeric import safe_divide


def taker_features(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    volume = frame["volume"].astype(float)
    quote_volume = frame["quote_volume"].astype(float)
    taker_buy_volume = frame["taker_buy_volume"].astype(float)
    taker_buy_quote_volume = frame["taker_buy_quote_volume"].astype(float)
    taker_sell_volume = volume - taker_buy_volume
    taker_sell_quote_volume = quote_volume - taker_buy_quote_volume
    taker_buy_ratio = pd.Series(
        safe_divide(taker_buy_quote_volume.to_numpy(dtype=float), quote_volume.to_numpy(dtype=float)),
        index=frame.index,
    )
    return pd.DataFrame(
        {
            "taker_buy_volume": taker_buy_volume,
            "taker_buy_quote_volume": taker_buy_quote_volume,
            "taker_sell_volume": taker_sell_volume,
            "taker_sell_quote_volume": taker_sell_quote_volume,
            "taker_buy_ratio": taker_buy_ratio,
            "taker_imbalance": taker_buy_ratio - 0.5,
        },
        index=frame.index,
    )
