from __future__ import annotations

from qabyss.schemas.common import ColumnSpec, DatasetSchema, parse_decimal, parse_int


KLINES_SCHEMA = DatasetSchema(
    dataset="klines",
    header=(
        "open_time",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "close_time",
        "quote_volume",
        "count",
        "taker_buy_volume",
        "taker_buy_quote_volume",
        "ignore",
    ),
    columns=(
        ColumnSpec("open_time", parse_int),
        ColumnSpec("open", parse_decimal),
        ColumnSpec("high", parse_decimal),
        ColumnSpec("low", parse_decimal),
        ColumnSpec("close", parse_decimal),
        ColumnSpec("volume", parse_decimal),
        ColumnSpec("close_time", parse_int),
        ColumnSpec("quote_volume", parse_decimal),
        ColumnSpec("count", parse_int),
        ColumnSpec("taker_buy_volume", parse_decimal),
        ColumnSpec("taker_buy_quote_volume", parse_decimal),
        ColumnSpec("ignore", parse_decimal),
    ),
)
