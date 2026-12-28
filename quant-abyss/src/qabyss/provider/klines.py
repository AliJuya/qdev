from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from qabyss.core.request import DataRequest
from qabyss.datasets.klines import (
    KLINE_COLUMNS,
    KLINE_INTEGER_COLUMNS,
    KLINE_SCALED_COLUMNS,
    KLINE_TIME_COLUMNS,
    discover_local_kline_months,
    locate_local_kline_month,
)
from qabyss.engines.arrow import read_request


def read_klines_dataframe(
    *,
    root: Path | None,
    symbol: str,
    interval: str,
    exchange: str,
    market: str,
    start: Any = None,
    end: Any = None,
    columns: Sequence[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
):
    request = DataRequest.from_inputs(
        dataset="klines",
        symbols=symbol,
        interval=interval,
        start=start,
        end=end,
        columns=columns,
        engine="arrow",
        output="pandas",
        timestamp_mode=timestamp_mode,
        numeric_mode=numeric_mode,
        include_symbol_column=False,
    )
    return read_request(root=root, exchange=exchange, market=market, request=request)


def read_klines_many(
    *,
    root: Path | None,
    symbols: Sequence[str],
    interval: str,
    exchange: str,
    market: str,
    start: Any = None,
    end: Any = None,
    columns: Sequence[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
):
    request = DataRequest.from_inputs(
        dataset="klines",
        symbols=symbols,
        interval=interval,
        start=start,
        end=end,
        columns=columns,
        engine="arrow",
        output="pandas",
        timestamp_mode=timestamp_mode,
        numeric_mode=numeric_mode,
        include_symbol_column=True,
    )
    return read_request(root=root, exchange=exchange, market=market, request=request)


__all__ = [
    "KLINE_COLUMNS",
    "KLINE_INTEGER_COLUMNS",
    "KLINE_SCALED_COLUMNS",
    "KLINE_TIME_COLUMNS",
    "discover_local_kline_months",
    "locate_local_kline_month",
    "read_klines_dataframe",
    "read_klines_many",
]
