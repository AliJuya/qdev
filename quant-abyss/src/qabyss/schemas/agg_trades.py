from __future__ import annotations

from qabyss.schemas.common import ColumnSpec, DatasetSchema, parse_bool, parse_decimal, parse_int


AGG_TRADES_SCHEMA = DatasetSchema(
    dataset="agg_trades",
    header=(
        "agg_trade_id",
        "price",
        "quantity",
        "first_trade_id",
        "last_trade_id",
        "transact_time",
        "is_buyer_maker",
    ),
    columns=(
        ColumnSpec("agg_trade_id", parse_int),
        ColumnSpec("price", parse_decimal),
        ColumnSpec("quantity", parse_decimal),
        ColumnSpec("first_trade_id", parse_int),
        ColumnSpec("last_trade_id", parse_int),
        ColumnSpec("transact_time", parse_int),
        ColumnSpec("is_buyer_maker", parse_bool),
    ),
)
