from __future__ import annotations

import pandas as pd

from qmyth.utils.frame import FrameLike, ensure_pandas_frame


def resample_ohlcv(
    data: FrameLike,
    *,
    rule: str,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    if dataset != "klines":
        raise ValueError("resample_ohlcv currently supports only klines data")

    def _resample(group: pd.DataFrame) -> pd.DataFrame:
        source = group.set_index("open_time")
        agg_map = {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
            "quote_volume": "sum",
            "count": "sum",
            "taker_buy_volume": "sum",
            "taker_buy_quote_volume": "sum",
        }
        existing = {key: value for key, value in agg_map.items() if key in source.columns}
        resampled = source.resample(rule, label="left", closed="left").agg(existing)
        resampled = resampled.dropna(subset=["open", "high", "low", "close"], how="any")
        resampled = resampled.reset_index()
        resampled["symbol"] = group.name
        return resampled

    return (
        frame.groupby("symbol", sort=False, group_keys=False)
        .apply(_resample)
        .reset_index(drop=True)
        .sort_values(["symbol", "open_time"])
        .reset_index(drop=True)
    )


def resample_quote_delta(
    data: FrameLike,
    *,
    rule: str,
    dataset: str = "klines",
) -> pd.DataFrame:
    frame = ensure_pandas_frame(data, dataset=dataset)
    if dataset != "klines":
        raise ValueError("resample_quote_delta currently supports only klines data")
    working = frame.loc[:, ["symbol", "open_time", "quote_volume", "taker_buy_quote_volume"]].copy()
    working["aggressive_quote_delta"] = (2.0 * working["taker_buy_quote_volume"].astype(float)) - working["quote_volume"].astype(float)

    def _resample(group: pd.DataFrame) -> pd.DataFrame:
        resampled = (
            group.set_index("open_time")[["aggressive_quote_delta"]]
            .resample(rule, label="left", closed="left")
            .sum()
            .reset_index()
        )
        resampled["symbol"] = group.name
        return resampled

    return (
        working.groupby("symbol", sort=False, group_keys=False)
        .apply(_resample)
        .reset_index(drop=True)
        .sort_values(["symbol", "open_time"])
        .reset_index(drop=True)
    )
