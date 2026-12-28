from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from qabyss.core.request import DataRequest
from qabyss.datasets.agg_trades import AGG_TRADE_COLUMNS, discover_local_agg_trade_months, locate_local_agg_trade_month
from qabyss.engines.arrow import read_request


def read_agg_trades_dataframe(
    *,
    root: Path | None,
    symbol: str,
    exchange: str,
    market: str,
    start: Any = None,
    end: Any = None,
    columns: Sequence[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
):
    request = DataRequest.from_inputs(
        dataset="agg_trades",
        symbols=symbol,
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


def read_agg_trades_many(
    *,
    root: Path | None,
    symbols: Sequence[str],
    exchange: str,
    market: str,
    start: Any = None,
    end: Any = None,
    columns: Sequence[str] | None = None,
    timestamp_mode: str = "datetime",
    numeric_mode: str = "float64",
):
    request = DataRequest.from_inputs(
        dataset="agg_trades",
        symbols=symbols,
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
    "AGG_TRADE_COLUMNS",
    "discover_local_agg_trade_months",
    "locate_local_agg_trade_month",
    "read_agg_trades_dataframe",
    "read_agg_trades_many",
]
