from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def delta_features(
    data: FrameLike,
    *,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    volume = frame["volume"].astype(float)
    quote_volume = frame["quote_volume"].astype(float)
    taker_buy_volume = frame["taker_buy_volume"].astype(float)
    taker_buy_quote_volume = frame["taker_buy_quote_volume"].astype(float)
    return pd.DataFrame(
        {
            "aggressive_base_delta": (2.0 * taker_buy_volume) - volume,
            "aggressive_quote_delta": (2.0 * taker_buy_quote_volume) - quote_volume,
        },
        index=frame.index,
    )
