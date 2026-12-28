from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from qabyss.config.settings import load_settings, normalize_market
from qabyss.core.request import DataRequest
from qabyss.core.result import DataScanResult
from qabyss.datasets.base import DatasetSpec
from qabyss.utils.time import YearMonth


SUPPORTED_KLINE_INTERVALS = (
    "1s",
    "1m",
    "3m",
    "5m",
    "15m",
    "30m",
    "1h",
    "2h",
    "4h",
    "6h",
    "8h",
    "12h",
    "1d",
    "3d",
    "1w",
    "1mo",
)

KLINE_COLUMNS = (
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
)
KLINE_TIME_COLUMNS = ("open_time", "close_time")
KLINE_SCALED_COLUMNS = (
    "open",
    "high",
    "low",
    "close",
    "volume",
    "quote_volume",
    "taker_buy_volume",
    "taker_buy_quote_volume",
)
KLINE_INTEGER_COLUMNS = ("open_time", "close_time", "count", "ignore")
MAX_INT64 = 2**63 - 1
MIN_INT64 = -(2**63)


@dataclass(frozen=True)
class LocalKlineMonth:
    year_month: YearMonth
    parquet_path: Path


@dataclass(frozen=True)
class KlineScanPlan:
    symbols: tuple[str, ...]
    interval: str
    requested_columns: tuple[str, ...]
    output_columns: tuple[str, ...]
    stored_columns: tuple[str, ...]
    include_symbol_column: bool
    start_ms: int | None
    end_ms: int | None
    timestamp_mode: str
    numeric_mode: str


def scan_klines_arrow(
    root: Path | None,
    exchange: str,
    market: str,
    request: DataRequest,
    spec: DatasetSpec,
) -> DataScanResult:
    plan = _build_klines_scan_plan(request, spec)
    symbol_tables: list[pa.Table] = []
    symbol_scales: dict[str, dict[str, int]] = {}
    single_symbol_scales: dict[str, int] = {}

    for symbol in plan.symbols:
        months = discover_local_kline_months(
            root=root,
            symbol=symbol,
            interval=plan.interval,
            exchange=exchange,
            market=market,
            start_ms=plan.start_ms,
            end_ms=plan.end_ms,
        )
        if not months:
            continue

        projected_tables: list[tuple[pa.Table, dict[str, int]]] = []
        global_scales = {column: 0 for column in KLINE_SCALED_COLUMNS if column in plan.stored_columns}
        read_columns = sorted(set(plan.stored_columns), key=KLINE_COLUMNS.index)

        for month in months:
            table = pq.read_table(month.parquet_path, columns=read_columns)
            schema_meta = table.schema.metadata or {}
            local_scales = {
                column: _decode_scale(schema_meta, column)
                for column in KLINE_SCALED_COLUMNS
                if column in table.column_names
            }
            for column, scale in local_scales.items():
                if column in global_scales:
                    global_scales[column] = max(global_scales[column], scale)
            projected_tables.append((table, local_scales))

        decoded_tables: list[pa.Table] = []
        for table, local_scales in projected_tables:
            filtered = _filter_table_by_open_time(table, start_ms=plan.start_ms, end_ms=plan.end_ms)
            if filtered.num_rows == 0:
                continue
            decoded_tables.append(
                _decode_klines_table(
                    filtered,
                    columns=plan.stored_columns,
                    local_scales=local_scales,
                    target_scales=global_scales,
                    timestamp_mode=plan.timestamp_mode,
                    numeric_mode=plan.numeric_mode,
                )
            )

        if not decoded_tables:
            continue

        symbol_table = pa.concat_tables(decoded_tables, promote_options="default")
        if plan.include_symbol_column:
            symbol_table = symbol_table.append_column("symbol", pa.array([symbol] * symbol_table.num_rows, type=pa.string()))
        symbol_tables.append(symbol_table)
        symbol_scales[symbol] = global_scales
        if len(plan.symbols) == 1:
            single_symbol_scales = global_scales

    if symbol_tables:
        table = pa.concat_tables(symbol_tables, promote_options="default")
        sort_keys = [("open_time", "ascending")]
        if plan.include_symbol_column:
            sort_keys.append(("symbol", "ascending"))
        table = table.sort_by(sort_keys)
    else:
        table = _empty_klines_table(plan.output_columns, timestamp_mode=plan.timestamp_mode, numeric_mode=plan.numeric_mode)

    table = table.select(list(plan.output_columns))

    metadata: dict[str, Any] = {
        "exchange": exchange,
        "market": normalize_market(market),
        "dataset": "klines",
        "interval": plan.interval,
        "timestamp_mode": plan.timestamp_mode,
        "numeric_mode": plan.numeric_mode,
        "start_ms": plan.start_ms,
        "end_ms": plan.end_ms,
        "engine": "arrow",
    }
    if plan.include_symbol_column:
        metadata["symbols"] = list(plan.symbols)
        metadata["symbols_count"] = len(plan.symbols)
        metadata["symbol_scales"] = symbol_scales
    elif plan.symbols:
        metadata["symbol"] = plan.symbols[0]
        metadata["scales"] = single_symbol_scales

    return DataScanResult(
        request=request,
        dataset_name=spec.name,
        table=table,
        metadata=metadata,
        pandas_collector=collect_klines_pandas,
    )


def collect_klines_pandas(table: pa.Table, metadata: dict[str, Any], request: DataRequest) -> pd.DataFrame:
    if table.num_rows == 0:
        frame = _empty_klines_frame(
            columns=table.column_names,
            timestamp_mode=request.timestamp_mode,
            numeric_mode=request.numeric_mode,
        )
        frame.attrs["qabyss"] = metadata
        return frame

    frame = table.to_pandas()
    if request.timestamp_mode == "datetime":
        for column in KLINE_TIME_COLUMNS:
            if column in frame.columns and frame[column].dtype == object:
                frame[column] = pd.to_datetime(frame[column], utc=True)
    frame.attrs["qabyss"] = metadata
    return frame.reset_index(drop=True)


def discover_local_kline_months(
    *,
    root: Path | None,
    symbol: str,
    interval: str,
    exchange: str,
    market: str,
    start_ms: int | None = None,
    end_ms: int | None = None,
) -> list[LocalKlineMonth]:
    parquet_root = _kline_dataset_root(
        root=root,
        symbol=symbol,
        interval=interval,
        exchange=exchange,
        market=market,
    ) / "parquet"
    if not parquet_root.exists():
        return []

    months: list[LocalKlineMonth] = []
    for year_dir in sorted(path for path in parquet_root.iterdir() if path.is_dir() and path.name.isdigit()):
        year = int(year_dir.name)
        for parquet_path in sorted(year_dir.glob("*.parquet")):
            if not parquet_path.stem.isdigit():
                continue
            month = int(parquet_path.stem)
            year_month = YearMonth(year, month)
            if not _month_overlaps_range(year_month, start_ms=start_ms, end_ms=end_ms):
                continue
            months.append(LocalKlineMonth(year_month=year_month, parquet_path=parquet_path))
    return months


def locate_local_kline_month(
    *,
    root: Path | None,
    symbol: str,
    interval: str,
    year: int,
    month: int,
    exchange: str,
    market: str,
) -> Path:
    return _kline_dataset_root(
        root=root,
        symbol=symbol,
        interval=interval,
        exchange=exchange,
        market=market,
    ) / "parquet" / f"{year:04d}" / f"{month:02d}.parquet"


def _build_klines_scan_plan(request: DataRequest, spec: DatasetSpec) -> KlineScanPlan:
    start_ms = _coerce_timestamp_ms(request.start)
    end_ms = _coerce_timestamp_ms(request.end)
    if start_ms is not None and end_ms is not None and start_ms >= end_ms:
        raise ValueError("start must be earlier than end")

    requested_columns = spec.default_columns if request.columns is None else tuple(request.columns)
    symbol_column_requested = "symbol" in requested_columns
    data_columns = tuple(column for column in requested_columns if column != "symbol")
    hidden_open_time = "open_time" not in data_columns
    stored_columns = data_columns if not hidden_open_time else (*data_columns, "open_time")
    include_symbol_column = request.wants_symbol_column or symbol_column_requested
    output_columns = requested_columns
    if include_symbol_column and "symbol" not in output_columns:
        output_columns = (*output_columns, "symbol")

    return KlineScanPlan(
        symbols=request.symbols,
        interval=request.interval or "",
        requested_columns=requested_columns,
        output_columns=output_columns,
        stored_columns=tuple(dict.fromkeys(stored_columns)),
        include_symbol_column=include_symbol_column,
        start_ms=start_ms,
        end_ms=end_ms,
        timestamp_mode=request.timestamp_mode,
        numeric_mode=request.numeric_mode,
    )


def _filter_table_by_open_time(table: pa.Table, *, start_ms: int | None, end_ms: int | None) -> pa.Table:
    if start_ms is None and end_ms is None:
        return table
    mask = None
    if start_ms is not None:
        mask = pc.greater_equal(table["open_time"], pa.scalar(start_ms, type=pa.int64()))
    if end_ms is not None:
        upper = pc.less(table["open_time"], pa.scalar(end_ms, type=pa.int64()))
        mask = upper if mask is None else pc.and_(mask, upper)
    if mask is None:
        return table
    return table.filter(mask)


def _decode_klines_table(
    table: pa.Table,
    *,
    columns: tuple[str, ...],
    local_scales: dict[str, int],
    target_scales: dict[str, int],
    timestamp_mode: str,
    numeric_mode: str,
) -> pa.Table:
    arrays: list[pa.Array] = []
    names: list[str] = []
    for column in columns:
        chunked = table[column]
        if column in KLINE_TIME_COLUMNS:
            arrays.append(_decode_time_array(chunked, timestamp_mode=timestamp_mode))
            names.append(column)
            continue
        if column == "count":
            arrays.append(_decode_integer_array(chunked, pa.int32()))
            names.append(column)
            continue
        if column == "ignore":
            arrays.append(_decode_integer_array(chunked, pa.int8()))
            names.append(column)
            continue
        if column in KLINE_SCALED_COLUMNS:
            arrays.append(
                _decode_scaled_array(
                    chunked,
                    local_scale=local_scales.get(column, 0),
                    target_scale=target_scales.get(column, local_scales.get(column, 0)),
                    numeric_mode=numeric_mode,
                )
            )
            names.append(column)
            continue
        raise ValueError(f"unexpected klines column '{column}'")
    return pa.table(arrays, names=names)


def _decode_time_array(column: pa.ChunkedArray, *, timestamp_mode: str) -> pa.Array:
    array = column.combine_chunks()
    if timestamp_mode == "ms":
        return pc.cast(array, pa.int64())
    return pc.cast(array, pa.timestamp("ms", tz="UTC"))


def _decode_integer_array(column: pa.ChunkedArray, data_type: pa.DataType) -> pa.Array:
    array = column.combine_chunks()
    return pc.cast(array, data_type)


def _decode_scaled_array(
    column: pa.ChunkedArray,
    *,
    local_scale: int,
    target_scale: int,
    numeric_mode: str,
) -> pa.Array:
    array = column.combine_chunks()
    if numeric_mode == "scaled_int":
        values = _arrow_integer_values(array)
        if local_scale < target_scale:
            factor = 10 ** (target_scale - local_scale)
            values = [int(value) * factor for value in values]
        if _fits_int64(values):
            return pa.array(values, type=pa.int64())
        return pa.array(values)

    if numeric_mode == "float64":
        values = _arrow_integer_values(array)
        divisor = float(10 ** local_scale)
        decoded = np.asarray(values, dtype=np.float64) / divisor
        return pa.array(decoded, type=pa.float64())

    values = [Decimal(int(value)).scaleb(-local_scale) for value in _arrow_integer_values(array)]
    return pa.array(values)


def _empty_klines_table(columns: tuple[str, ...], *, timestamp_mode: str, numeric_mode: str) -> pa.Table:
    arrays: list[pa.Array] = []
    names: list[str] = []
    for column in columns:
        names.append(column)
        if column in KLINE_TIME_COLUMNS:
            array_type = pa.timestamp("ms", tz="UTC") if timestamp_mode == "datetime" else pa.int64()
            arrays.append(pa.array([], type=array_type))
            continue
        if column == "count":
            arrays.append(pa.array([], type=pa.int32()))
            continue
        if column == "ignore":
            arrays.append(pa.array([], type=pa.int8()))
            continue
        if column in KLINE_SCALED_COLUMNS:
            if numeric_mode == "float64":
                arrays.append(pa.array([], type=pa.float64()))
            elif numeric_mode == "scaled_int":
                arrays.append(pa.array([], type=pa.int64()))
            else:
                arrays.append(pa.array([], type=pa.decimal128(38, 12)))
            continue
        if column == "symbol":
            arrays.append(pa.array([], type=pa.string()))
            continue
        arrays.append(pa.array([], type=pa.null()))
    return pa.table(arrays, names=names)


def _empty_klines_frame(*, columns: list[str], timestamp_mode: str, numeric_mode: str) -> pd.DataFrame:
    payload: dict[str, pd.Series] = {}
    for column in columns:
        if column in KLINE_TIME_COLUMNS:
            if timestamp_mode == "datetime":
                payload[column] = pd.Series(pd.DatetimeIndex([], tz="UTC"))
            else:
                payload[column] = pd.Series(dtype="int64")
        elif column == "count":
            payload[column] = pd.Series(dtype="int32")
        elif column == "ignore":
            payload[column] = pd.Series(dtype="int8")
        elif column in KLINE_SCALED_COLUMNS:
            if numeric_mode == "float64":
                payload[column] = pd.Series(dtype="float64")
            else:
                payload[column] = pd.Series(dtype=object)
        elif column == "symbol":
            payload[column] = pd.Series(dtype=object)
        else:
            payload[column] = pd.Series(dtype=object)
    return pd.DataFrame(payload)


def _kline_dataset_root(
    *,
    root: Path | None,
    symbol: str,
    interval: str,
    exchange: str,
    market: str,
) -> Path:
    settings_root = load_settings(root).data_root if root is None else root
    return settings_root / exchange / normalize_market(market) / symbol.upper() / "klines" / interval


def _month_overlaps_range(year_month: YearMonth, *, start_ms: int | None, end_ms: int | None) -> bool:
    month_start = _year_month_start_ms(year_month)
    month_end = _year_month_start_ms(year_month.next_month())
    if start_ms is not None and month_end <= start_ms:
        return False
    if end_ms is not None and month_start >= end_ms:
        return False
    return True


def _year_month_start_ms(year_month: YearMonth) -> int:
    timestamp = dt.datetime(year_month.year, year_month.month, 1, tzinfo=dt.timezone.utc)
    return int(timestamp.timestamp() * 1000)


def _decode_scale(metadata: dict[bytes, bytes], column: str) -> int:
    key = f"qabyss.scale.{column}".encode("utf-8")
    value = metadata.get(key)
    if value is None:
        return 0
    return int(value.decode("utf-8"))


def _coerce_timestamp_ms(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)

    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return int(timestamp.value // 1_000_000)


def _arrow_integer_values(array: pa.Array) -> list[int]:
    if pa.types.is_integer(array.type):
        return [int(value) for value in array.to_numpy(zero_copy_only=False)]
    return [int(value) for value in array.to_pylist()]


def _fits_int64(values: Iterable[int]) -> bool:
    return all(MIN_INT64 <= int(value) <= MAX_INT64 for value in values)


KLINE_DATASET_SPEC = DatasetSpec(
    name="klines",
    source_name="klines",
    path_name="klines",
    requires_interval=True,
    description="Candlestick data.",
    time_column="open_time",
    default_columns=KLINE_COLUMNS,
    supported_columns=KLINE_COLUMNS,
    sort_columns=("open_time",),
    primary_key=("open_time",),
    price_columns=("open", "high", "low", "close"),
    quantity_columns=("volume", "quote_volume", "taker_buy_volume", "taker_buy_quote_volume"),
    arrow_scanner=scan_klines_arrow,
)


__all__ = [
    "KLINE_COLUMNS",
    "KLINE_DATASET_SPEC",
    "KLINE_INTEGER_COLUMNS",
    "KLINE_SCALED_COLUMNS",
    "KLINE_TIME_COLUMNS",
    "SUPPORTED_KLINE_INTERVALS",
    "discover_local_kline_months",
    "locate_local_kline_month",
]
