from __future__ import annotations

from qmyth.core.types import DatasetName

SYMBOL_COLUMN = "symbol"
QABYSS_ATTR_KEY = "qabyss"
QMYTH_ATTR_KEY = "qmyth"

KLINE_REQUIRED_COLUMNS = ("open_time", "open", "high", "low", "close", "volume")
KLINE_OPTIONAL_COLUMNS = (
    "close_time",
    "quote_volume",
    "count",
    "taker_buy_volume",
    "taker_buy_quote_volume",
    "ignore",
)
KLINE_SOURCE_COLUMNS = KLINE_REQUIRED_COLUMNS + KLINE_OPTIONAL_COLUMNS
KLINE_FRAME_COLUMNS = KLINE_SOURCE_COLUMNS + (SYMBOL_COLUMN,)

AGG_TRADE_REQUIRED_COLUMNS = ("transact_time", "price", "quantity", "is_buyer_maker")
AGG_TRADE_OPTIONAL_COLUMNS = ("agg_trade_id", "first_trade_id", "last_trade_id")
AGG_TRADE_SOURCE_COLUMNS = AGG_TRADE_REQUIRED_COLUMNS + AGG_TRADE_OPTIONAL_COLUMNS
AGG_TRADE_FRAME_COLUMNS = AGG_TRADE_SOURCE_COLUMNS + (SYMBOL_COLUMN,)

DATASET_REQUIRED_COLUMNS: dict[DatasetName, tuple[str, ...]] = {
    "klines": KLINE_REQUIRED_COLUMNS,
    "agg_trades": AGG_TRADE_REQUIRED_COLUMNS,
}

DATASET_OPTIONAL_COLUMNS: dict[DatasetName, tuple[str, ...]] = {
    "klines": KLINE_OPTIONAL_COLUMNS,
    "agg_trades": AGG_TRADE_OPTIONAL_COLUMNS,
}

DATASET_SOURCE_COLUMNS: dict[DatasetName, tuple[str, ...]] = {
    "klines": KLINE_SOURCE_COLUMNS,
    "agg_trades": AGG_TRADE_SOURCE_COLUMNS,
}

DATASET_FRAME_COLUMNS: dict[DatasetName, tuple[str, ...]] = {
    "klines": KLINE_FRAME_COLUMNS,
    "agg_trades": AGG_TRADE_FRAME_COLUMNS,
}

DATASET_TIME_COLUMN: dict[DatasetName, str] = {
    "klines": "open_time",
    "agg_trades": "transact_time",
}

DATASET_SORT_COLUMNS: dict[DatasetName, tuple[str, str]] = {
    "klines": (SYMBOL_COLUMN, "open_time"),
    "agg_trades": (SYMBOL_COLUMN, "transact_time"),
}
