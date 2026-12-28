from __future__ import annotations

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from qabyss.catalog.symbol_status import load_symbol_metadata, refresh_symbol_data_state
from qabyss.config.datasets import resolve_dataset
from qabyss.config.settings import load_settings
from qabyss.core.request import DataRequest
from qabyss.engines.arrow import read_request
from qabyss.exceptions import DataValidationError
from qabyss.ingest.downloader import DownloadedDailyArchive, DownloadedMonthlyArchive, MonthlyDownloadRequest
from qabyss.ingest.parser import parse_csv_file
from qabyss.schemas.agg_trades import AGG_TRADES_SCHEMA
from qabyss.utils.paths import canonical_month_path


MAX_INT64 = 2**63 - 1
MIN_INT64 = -(2**63)
DECIMAL_0 = pa.decimal128(38, 0)
AGG_TRADES_WRITE_BATCH_ROWS = 250_000
KLINE_PRICE_COLUMNS = ("open", "high", "low", "close")
KLINE_VOLUME_COLUMNS = ("volume", "taker_buy_volume")
KLINE_QUOTE_COLUMNS = ("quote_volume", "taker_buy_quote_volume")
AGG_TRADE_PRICE_COLUMNS = ("price",)
AGG_TRADE_QUANTITY_COLUMNS = ("quantity",)


@dataclass(frozen=True)
class WrittenMonthlyParquet:
    request: MonthlyDownloadRequest
    parquet_path: Path
    row_count: int
    compression: str
    reused_existing_file: bool


@dataclass(frozen=True)
class _AggTradesCsvScan:
    row_count: int
    min_transact_time: int
    max_transact_time: int
    price_scale: int
    quantity_scale: int
    price_storage_type: str
    quantity_storage_type: str


class MonthlyParquetWriter:
    def __init__(
        self,
        data_root: Path | None = None,
        *,
        compression: str = "zstd",
        compression_level: int = 7,
    ) -> None:
        self.settings = load_settings(data_root)
        self.compression = compression
        self.compression_level = compression_level

    def write_download(
        self,
        download: DownloadedMonthlyArchive,
        *,
        overwrite: bool = False,
    ) -> WrittenMonthlyParquet:
        if download.extracted_csv_path is None:
            raise ValueError("download does not have an extracted CSV path")
        return self.write_month_from_csv(download.request, download.extracted_csv_path, overwrite=overwrite)

    def write_daily_download(self, download: DownloadedDailyArchive) -> WrittenMonthlyParquet:
        if download.extracted_csv_path is None:
            raise ValueError("daily download does not have an extracted CSV path")
        month_request = MonthlyDownloadRequest(
            symbol=download.request.symbol,
            dataset=download.request.dataset,
            year=download.request.year,
            month=download.request.month,
            interval=download.request.interval,
            exchange=download.request.exchange,
            market=download.request.market,
        )
        return self.merge_month_from_csvs(
            month_request,
            [download.extracted_csv_path],
            source_label=str(download.extracted_csv_path),
        )

    def inspect_existing_month(self, request: MonthlyDownloadRequest) -> WrittenMonthlyParquet | None:
        parquet_path = canonical_month_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        if not parquet_path.exists():
            return None

        metadata = pq.read_metadata(parquet_path)
        return WrittenMonthlyParquet(
            request=request,
            parquet_path=parquet_path,
            row_count=metadata.num_rows,
            compression=self.compression,
            reused_existing_file=True,
        )

    def write_month_from_csv(
        self,
        request: MonthlyDownloadRequest,
        csv_path: Path,
        *,
        overwrite: bool = False,
    ) -> WrittenMonthlyParquet:
        dataset_name = resolve_dataset(request.dataset).name
        if dataset_name == "agg_trades":
            return self._write_agg_trades_month_from_csv_streaming(
                request,
                csv_path,
                overwrite=overwrite,
            )
        rows = parse_csv_file(csv_path, request.dataset)
        return self.write_month_from_rows(
            request,
            rows,
            overwrite=overwrite,
            source_label=str(csv_path),
        )

    def merge_month_from_csvs(
        self,
        request: MonthlyDownloadRequest,
        csv_paths: list[Path],
        *,
        source_label: str,
    ) -> WrittenMonthlyParquet:
        new_rows: list[dict[str, object]] = []
        for csv_path in csv_paths:
            new_rows.extend(parse_csv_file(csv_path, request.dataset))
        existing_rows = self._load_existing_month_rows(request)
        merged_rows = self._merge_rows(request, existing_rows, new_rows)
        return self.write_month_from_rows(
            request,
            merged_rows,
            overwrite=True,
            source_label=source_label,
        )

    def write_month_from_rows(
        self,
        request: MonthlyDownloadRequest,
        rows: list[dict[str, object]],
        *,
        overwrite: bool = False,
        source_label: str,
    ) -> WrittenMonthlyParquet:
        parquet_path = canonical_month_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        parquet_path.parent.mkdir(parents=True, exist_ok=True)

        if parquet_path.exists() and not overwrite:
            refresh_symbol_data_state(
                request.symbol,
                root=self.settings.data_root,
                exchange=request.exchange,
                market=request.market,
            )
            existing = self.inspect_existing_month(request)
            assert existing is not None
            return existing

        dataset_name = resolve_dataset(request.dataset).name
        if dataset_name == "klines":
            table = self._build_klines_table(rows, request, source_label)
        elif dataset_name == "agg_trades":
            table = self._build_agg_trades_table(rows, request, source_label)
        else:
            raise NotImplementedError(f"parquet writing is not implemented for dataset '{request.dataset}' yet")

        temp_path = parquet_path.with_suffix(".parquet.part")
        pq.write_table(
            table,
            temp_path,
            compression=self.compression,
            compression_level=self.compression_level,
            use_dictionary=False,
            write_statistics=True,
        )
        temp_path.replace(parquet_path)

        refresh_symbol_data_state(
            request.symbol,
            root=self.settings.data_root,
            exchange=request.exchange,
            market=request.market,
        )

        return WrittenMonthlyParquet(
            request=request,
            parquet_path=parquet_path,
            row_count=table.num_rows,
            compression=self.compression,
            reused_existing_file=False,
        )

    def _write_agg_trades_month_from_csv_streaming(
        self,
        request: MonthlyDownloadRequest,
        csv_path: Path,
        *,
        overwrite: bool = False,
    ) -> WrittenMonthlyParquet:
        parquet_path = canonical_month_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        parquet_path.parent.mkdir(parents=True, exist_ok=True)

        if parquet_path.exists() and not overwrite:
            refresh_symbol_data_state(
                request.symbol,
                root=self.settings.data_root,
                exchange=request.exchange,
                market=request.market,
            )
            existing = self.inspect_existing_month(request)
            assert existing is not None
            return existing

        scan = self._scan_agg_trades_csv(csv_path, request)
        schema = self._build_agg_trades_streaming_schema(
            request=request,
            source_label=str(csv_path),
            scan=scan,
        )
        temp_path = parquet_path.with_suffix(".parquet.part")
        rows_written = 0
        writer = pq.ParquetWriter(
            temp_path,
            schema=schema,
            compression=self.compression,
            compression_level=self.compression_level,
            use_dictionary=False,
            write_statistics=True,
        )
        try:
            batch = self._empty_agg_trades_batch()
            for row in self._iter_agg_trades_csv_rows(csv_path):
                self._append_agg_trades_batch_row(
                    batch=batch,
                    row=row,
                    scan=scan,
                )
                if len(batch["agg_trade_id"]) >= AGG_TRADES_WRITE_BATCH_ROWS:
                    table = self._build_agg_trades_batch_table(batch=batch, scan=scan, schema=schema)
                    writer.write_table(table, row_group_size=table.num_rows)
                    rows_written += table.num_rows
                    batch = self._empty_agg_trades_batch()
            if batch["agg_trade_id"]:
                table = self._build_agg_trades_batch_table(batch=batch, scan=scan, schema=schema)
                writer.write_table(table, row_group_size=table.num_rows)
                rows_written += table.num_rows
        finally:
            writer.close()

        temp_path.replace(parquet_path)
        refresh_symbol_data_state(
            request.symbol,
            root=self.settings.data_root,
            exchange=request.exchange,
            market=request.market,
        )
        return WrittenMonthlyParquet(
            request=request,
            parquet_path=parquet_path,
            row_count=rows_written,
            compression=self.compression,
            reused_existing_file=False,
        )

    def _scan_agg_trades_csv(
        self,
        csv_path: Path,
        request: MonthlyDownloadRequest,
    ) -> _AggTradesCsvScan:
        min_transact_time: int | None = None
        max_transact_time: int | None = None
        row_count = 0
        observed_price_scale = 0
        observed_quantity_scale = 0
        max_price_integer_digits = 0
        max_quantity_integer_digits = 0

        for row in self._iter_agg_trades_csv_rows(csv_path):
            transact_time = _parse_required_int(row[5], column_name="transact_time", dataset_name=request.dataset)
            min_transact_time = transact_time if min_transact_time is None else min(min_transact_time, transact_time)
            max_transact_time = transact_time if max_transact_time is None else max(max_transact_time, transact_time)
            observed_price_scale = max(observed_price_scale, _decimal_text_scale(row[1]))
            observed_quantity_scale = max(observed_quantity_scale, _decimal_text_scale(row[2]))
            max_price_integer_digits = max(max_price_integer_digits, _decimal_text_integer_digits(row[1]))
            max_quantity_integer_digits = max(max_quantity_integer_digits, _decimal_text_integer_digits(row[2]))
            row_count += 1

        if row_count == 0 or min_transact_time is None or max_transact_time is None:
            raise DataValidationError(f"csv for dataset '{request.dataset}' contains no data rows")

        symbol_metadata = self._load_symbol_metadata_safe(request)
        filter_scales = _extract_filter_scales(symbol_metadata.get("filters", []) if symbol_metadata is not None else [])
        price_scale = max(observed_price_scale, filter_scales["price_scale"] or 0)
        quantity_scale = max(observed_quantity_scale, filter_scales["quantity_scale"] or 0)

        price_storage_type = "int64"
        quantity_storage_type = "int64"
        if _needs_int64_safety_scan(max_price_integer_digits, price_scale) or _needs_int64_safety_scan(max_quantity_integer_digits, quantity_scale):
            price_storage_type, quantity_storage_type = self._scan_agg_trades_storage_types(
                csv_path=csv_path,
                dataset_name=request.dataset,
                price_scale=price_scale,
                quantity_scale=quantity_scale,
            )

        return _AggTradesCsvScan(
            row_count=row_count,
            min_transact_time=min_transact_time,
            max_transact_time=max_transact_time,
            price_scale=price_scale,
            quantity_scale=quantity_scale,
            price_storage_type=price_storage_type,
            quantity_storage_type=quantity_storage_type,
        )

    def _scan_agg_trades_storage_types(
        self,
        *,
        csv_path: Path,
        dataset_name: str,
        price_scale: int,
        quantity_scale: int,
    ) -> tuple[str, str]:
        price_storage_type = "int64"
        quantity_storage_type = "int64"
        for row in self._iter_agg_trades_csv_rows(csv_path):
            if price_storage_type == "int64":
                price_value = _scale_decimal_text(row[1], price_scale)
                if not (MIN_INT64 <= price_value <= MAX_INT64):
                    price_storage_type = "decimal128(38,0)"
            if quantity_storage_type == "int64":
                quantity_value = _scale_decimal_text(row[2], quantity_scale)
                if not (MIN_INT64 <= quantity_value <= MAX_INT64):
                    quantity_storage_type = "decimal128(38,0)"
            if price_storage_type != "int64" and quantity_storage_type != "int64":
                break
        return price_storage_type, quantity_storage_type

    def _build_agg_trades_streaming_schema(
        self,
        *,
        request: MonthlyDownloadRequest,
        source_label: str,
        scan: _AggTradesCsvScan,
    ) -> pa.Schema:
        metadata = {
            b"qabyss.dataset": request.dataset.encode("utf-8"),
            b"qabyss.exchange": request.exchange.encode("utf-8"),
            b"qabyss.market": request.market.encode("utf-8"),
            b"qabyss.symbol": request.symbol.encode("utf-8"),
            b"qabyss.interval": b"",
            b"qabyss.year_month": f"{request.year:04d}-{request.month:02d}".encode("utf-8"),
            b"qabyss.schema_version": b"agg_trades.v1.scaled_int",
            b"qabyss.source_csv_path": source_label.encode("utf-8"),
            b"qabyss.compression": self.compression.encode("utf-8"),
            b"qabyss.transact_time_min": str(scan.min_transact_time).encode("utf-8"),
            b"qabyss.transact_time_max": str(scan.max_transact_time).encode("utf-8"),
            b"qabyss.time_column": b"transact_time",
            b"qabyss.time_min": str(scan.min_transact_time).encode("utf-8"),
            b"qabyss.time_max": str(scan.max_transact_time).encode("utf-8"),
            b"qabyss.scale.price": str(scan.price_scale).encode("utf-8"),
            b"qabyss.scale.quantity": str(scan.quantity_scale).encode("utf-8"),
            b"qabyss.storage_type.price": scan.price_storage_type.encode("utf-8"),
            b"qabyss.storage_type.quantity": scan.quantity_storage_type.encode("utf-8"),
        }
        return pa.schema(
            [
                pa.field("agg_trade_id", pa.int64()),
                pa.field("price", pa.int64() if scan.price_storage_type == "int64" else DECIMAL_0),
                pa.field("quantity", pa.int64() if scan.quantity_storage_type == "int64" else DECIMAL_0),
                pa.field("first_trade_id", pa.int64()),
                pa.field("last_trade_id", pa.int64()),
                pa.field("transact_time", pa.int64()),
                pa.field("is_buyer_maker", pa.bool_()),
            ]
        ).with_metadata(metadata)

    def _empty_agg_trades_batch(self) -> dict[str, list[object]]:
        return {
            "agg_trade_id": [],
            "price": [],
            "quantity": [],
            "first_trade_id": [],
            "last_trade_id": [],
            "transact_time": [],
            "is_buyer_maker": [],
        }

    def _append_agg_trades_batch_row(
        self,
        *,
        batch: dict[str, list[object]],
        row: list[str],
        scan: _AggTradesCsvScan,
    ) -> None:
        batch["agg_trade_id"].append(_parse_required_int(row[0], column_name="agg_trade_id", dataset_name="agg_trades"))
        batch["price"].append(_scale_decimal_text(row[1], scan.price_scale))
        batch["quantity"].append(_scale_decimal_text(row[2], scan.quantity_scale))
        batch["first_trade_id"].append(_parse_required_int(row[3], column_name="first_trade_id", dataset_name="agg_trades"))
        batch["last_trade_id"].append(_parse_required_int(row[4], column_name="last_trade_id", dataset_name="agg_trades"))
        batch["transact_time"].append(_parse_required_int(row[5], column_name="transact_time", dataset_name="agg_trades"))
        batch["is_buyer_maker"].append(_parse_required_bool(row[6], column_name="is_buyer_maker", dataset_name="agg_trades"))

    def _build_agg_trades_batch_table(
        self,
        *,
        batch: dict[str, list[object]],
        scan: _AggTradesCsvScan,
        schema: pa.Schema,
    ) -> pa.Table:
        price_values = batch["price"]
        quantity_values = batch["quantity"]
        arrays = [
            pa.array(batch["agg_trade_id"], type=pa.int64()),
            _build_scaled_array(price_values, scan.price_storage_type),
            _build_scaled_array(quantity_values, scan.quantity_storage_type),
            pa.array(batch["first_trade_id"], type=pa.int64()),
            pa.array(batch["last_trade_id"], type=pa.int64()),
            pa.array(batch["transact_time"], type=pa.int64()),
            pa.array(batch["is_buyer_maker"], type=pa.bool_()),
        ]
        return pa.Table.from_arrays(arrays, schema=schema)

    def _iter_agg_trades_csv_rows(self, csv_path: Path) -> Any:
        with csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            try:
                first_row = next(reader)
            except StopIteration as exc:
                raise DataValidationError(f"empty csv for dataset 'agg_trades'") from exc

            if tuple(first_row) == AGG_TRADES_SCHEMA.header:
                rows = reader
            else:
                self._validate_agg_trades_csv_row(first_row)
                yield first_row
                rows = reader

            for row in rows:
                self._validate_agg_trades_csv_row(row)
                yield row

    def _validate_agg_trades_csv_row(self, row: list[str]) -> None:
        if len(row) != len(AGG_TRADES_SCHEMA.columns):
            raise DataValidationError(
                f"row length mismatch for agg_trades: expected {len(AGG_TRADES_SCHEMA.columns)}, received {len(row)}"
            )

    def _load_existing_month_rows(self, request: MonthlyDownloadRequest) -> list[dict[str, object]]:
        parquet_path = canonical_month_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.settings.data_root,
        )
        if not parquet_path.exists():
            return []

        start = f"{request.year:04d}-{request.month:02d}-01T00:00:00Z"
        if request.month == 12:
            end = f"{request.year + 1:04d}-01-01T00:00:00Z"
        else:
            end = f"{request.year:04d}-{request.month + 1:02d}-01T00:00:00Z"

        data_request = DataRequest.from_inputs(
            dataset=request.dataset,
            symbols=request.symbol,
            interval=request.interval,
            start=start,
            end=end,
            columns=resolve_dataset(request.dataset).default_columns,
            engine="arrow",
            output="pandas",
            numeric_mode="decimal",
            timestamp_mode="ms",
            include_symbol_column=False,
        )
        frame = read_request(
            root=self.settings.data_root,
            exchange=request.exchange,
            market=request.market,
            request=data_request,
        )
        if not isinstance(frame, pd.DataFrame) or frame.empty:
            return []
        return frame.to_dict(orient="records")

    def _merge_rows(
        self,
        request: MonthlyDownloadRequest,
        existing_rows: list[dict[str, object]],
        new_rows: list[dict[str, object]],
    ) -> list[dict[str, object]]:
        if not existing_rows and not new_rows:
            return []
        dataset_spec = resolve_dataset(request.dataset)
        frame = pd.DataFrame(existing_rows + new_rows)
        for column in dataset_spec.default_columns:
            if column not in frame.columns:
                frame[column] = None
        frame = frame.loc[:, list(dataset_spec.default_columns)].copy()
        if dataset_spec.primary_key:
            frame = frame.drop_duplicates(subset=list(dataset_spec.primary_key), keep="last")
        if dataset_spec.sort_columns:
            frame = frame.sort_values(list(dataset_spec.sort_columns), kind="stable")
        return frame.to_dict(orient="records")

    def _build_klines_table(
        self,
        rows: list[dict[str, object]],
        request: MonthlyDownloadRequest,
        csv_path: Path | str,
    ) -> pa.Table:
        metadata = {
            b"qabyss.dataset": request.dataset.encode("utf-8"),
            b"qabyss.exchange": request.exchange.encode("utf-8"),
            b"qabyss.market": request.market.encode("utf-8"),
            b"qabyss.symbol": request.symbol.encode("utf-8"),
            b"qabyss.interval": (request.interval or "").encode("utf-8"),
            b"qabyss.year_month": f"{request.year:04d}-{request.month:02d}".encode("utf-8"),
            b"qabyss.schema_version": b"klines.v2.scaled_int",
            b"qabyss.source_csv_path": str(csv_path).encode("utf-8"),
            b"qabyss.compression": self.compression.encode("utf-8"),
            b"qabyss.open_time_min": str(min(int(row["open_time"]) for row in rows)).encode("utf-8"),
            b"qabyss.open_time_max": str(max(int(row["open_time"]) for row in rows)).encode("utf-8"),
            b"qabyss.close_time_min": str(min(int(row["close_time"]) for row in rows)).encode("utf-8"),
            b"qabyss.close_time_max": str(max(int(row["close_time"]) for row in rows)).encode("utf-8"),
        }
        scale_plan = self._derive_klines_scale_plan(rows, request)
        columns: dict[str, pa.Array] = {
            "open_time": pa.array([int(row["open_time"]) for row in rows], type=pa.int64()),
            "close_time": pa.array([int(row["close_time"]) for row in rows], type=pa.int64()),
            "count": pa.array([int(row["count"]) for row in rows], type=pa.int32()),
            "ignore": pa.array([int(_decimal_or_zero(row["ignore"])) for row in rows], type=pa.int8()),
        }
        fields: list[pa.Field] = [
            pa.field("open_time", pa.int64()),
            pa.field("close_time", pa.int64()),
            pa.field("count", pa.int32()),
            pa.field("ignore", pa.int8()),
        ]

        for column_name in (*KLINE_PRICE_COLUMNS, *KLINE_VOLUME_COLUMNS, *KLINE_QUOTE_COLUMNS):
            scale = scale_plan[column_name]
            values = [_scale_decimal(_decimal_or_zero(row[column_name]), scale) for row in rows]
            array, storage_type = _build_integer_array(values)
            columns[column_name] = array
            fields.append(pa.field(column_name, array.type))
            metadata[f"qabyss.scale.{column_name}".encode("utf-8")] = str(scale).encode("utf-8")
            metadata[f"qabyss.storage_type.{column_name}".encode("utf-8")] = storage_type.encode("utf-8")

        ordered_field_names = (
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
        schema = pa.schema([next(field for field in fields if field.name == name) for name in ordered_field_names]).with_metadata(metadata)
        ordered_columns = {name: columns[name] for name in ordered_field_names}
        return pa.Table.from_pydict(ordered_columns, schema=schema)

    def _build_agg_trades_table(
        self,
        rows: list[dict[str, object]],
        request: MonthlyDownloadRequest,
        csv_path: Path | str,
    ) -> pa.Table:
        metadata = {
            b"qabyss.dataset": request.dataset.encode("utf-8"),
            b"qabyss.exchange": request.exchange.encode("utf-8"),
            b"qabyss.market": request.market.encode("utf-8"),
            b"qabyss.symbol": request.symbol.encode("utf-8"),
            b"qabyss.interval": b"",
            b"qabyss.year_month": f"{request.year:04d}-{request.month:02d}".encode("utf-8"),
            b"qabyss.schema_version": b"agg_trades.v1.scaled_int",
            b"qabyss.source_csv_path": str(csv_path).encode("utf-8"),
            b"qabyss.compression": self.compression.encode("utf-8"),
            b"qabyss.transact_time_min": str(min(int(row["transact_time"]) for row in rows)).encode("utf-8"),
            b"qabyss.transact_time_max": str(max(int(row["transact_time"]) for row in rows)).encode("utf-8"),
            b"qabyss.time_column": b"transact_time",
            b"qabyss.time_min": str(min(int(row["transact_time"]) for row in rows)).encode("utf-8"),
            b"qabyss.time_max": str(max(int(row["transact_time"]) for row in rows)).encode("utf-8"),
        }
        scale_plan = self._derive_agg_trades_scale_plan(rows, request)
        columns: dict[str, pa.Array] = {
            "agg_trade_id": pa.array([int(row["agg_trade_id"]) for row in rows], type=pa.int64()),
            "first_trade_id": pa.array([int(row["first_trade_id"]) for row in rows], type=pa.int64()),
            "last_trade_id": pa.array([int(row["last_trade_id"]) for row in rows], type=pa.int64()),
            "transact_time": pa.array([int(row["transact_time"]) for row in rows], type=pa.int64()),
            "is_buyer_maker": pa.array([bool(row["is_buyer_maker"]) for row in rows], type=pa.bool_()),
        }
        fields: list[pa.Field] = [
            pa.field("agg_trade_id", pa.int64()),
            pa.field("first_trade_id", pa.int64()),
            pa.field("last_trade_id", pa.int64()),
            pa.field("transact_time", pa.int64()),
            pa.field("is_buyer_maker", pa.bool_()),
        ]

        for column_name in (*AGG_TRADE_PRICE_COLUMNS, *AGG_TRADE_QUANTITY_COLUMNS):
            scale = scale_plan[column_name]
            values = [_scale_decimal(_decimal_or_zero(row[column_name]), scale) for row in rows]
            array, storage_type = _build_integer_array(values)
            columns[column_name] = array
            fields.append(pa.field(column_name, array.type))
            metadata[f"qabyss.scale.{column_name}".encode("utf-8")] = str(scale).encode("utf-8")
            metadata[f"qabyss.storage_type.{column_name}".encode("utf-8")] = storage_type.encode("utf-8")

        ordered_field_names = (
            "agg_trade_id",
            "price",
            "quantity",
            "first_trade_id",
            "last_trade_id",
            "transact_time",
            "is_buyer_maker",
        )
        schema = pa.schema([next(field for field in fields if field.name == name) for name in ordered_field_names]).with_metadata(metadata)
        ordered_columns = {name: columns[name] for name in ordered_field_names}
        return pa.Table.from_pydict(ordered_columns, schema=schema)

    def _derive_klines_scale_plan(
        self,
        rows: list[dict[str, object]],
        request: MonthlyDownloadRequest,
    ) -> dict[str, int]:
        symbol_metadata = self._load_symbol_metadata_safe(request)
        filter_scales = _extract_filter_scales(symbol_metadata.get("filters", []) if symbol_metadata is not None else [])

        observed_price_scale = max(_decimal_scale(_decimal_or_zero(row[column])) for row in rows for column in KLINE_PRICE_COLUMNS)
        observed_volume_scale = max(_decimal_scale(_decimal_or_zero(row[column])) for row in rows for column in KLINE_VOLUME_COLUMNS)
        observed_quote_scale = max(_decimal_scale(_decimal_or_zero(row[column])) for row in rows for column in KLINE_QUOTE_COLUMNS)

        price_scale = max(observed_price_scale, filter_scales["price_scale"] or 0)
        volume_scale = max(observed_volume_scale, filter_scales["quantity_scale"] or 0)
        quote_scale_floor = price_scale + volume_scale if price_scale or volume_scale else 0
        quote_scale = max(observed_quote_scale, quote_scale_floor)

        return {
            "open": price_scale,
            "high": price_scale,
            "low": price_scale,
            "close": price_scale,
            "volume": volume_scale,
            "taker_buy_volume": volume_scale,
            "quote_volume": quote_scale,
            "taker_buy_quote_volume": quote_scale,
        }

    def _derive_agg_trades_scale_plan(
        self,
        rows: list[dict[str, object]],
        request: MonthlyDownloadRequest,
    ) -> dict[str, int]:
        symbol_metadata = self._load_symbol_metadata_safe(request)
        filter_scales = _extract_filter_scales(symbol_metadata.get("filters", []) if symbol_metadata is not None else [])

        observed_price_scale = max(_decimal_scale(_decimal_or_zero(row[column])) for row in rows for column in AGG_TRADE_PRICE_COLUMNS)
        observed_quantity_scale = max(_decimal_scale(_decimal_or_zero(row[column])) for row in rows for column in AGG_TRADE_QUANTITY_COLUMNS)

        price_scale = max(observed_price_scale, filter_scales["price_scale"] or 0)
        quantity_scale = max(observed_quantity_scale, filter_scales["quantity_scale"] or 0)

        return {
            "price": price_scale,
            "quantity": quantity_scale,
        }

    def _load_symbol_metadata_safe(self, request: MonthlyDownloadRequest) -> dict[str, Any] | None:
        try:
            return load_symbol_metadata(
                request.symbol,
                root=self.settings.data_root,
                exchange=request.exchange,
                market=request.market,
            )
        except FileNotFoundError:
            return None


def _decimal_or_zero(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal("0")
    return Decimal(str(value))


def _decimal_scale(value: Decimal) -> int:
    exponent = value.as_tuple().exponent
    return -exponent if exponent < 0 else 0


def _extract_filter_scales(filters: list[dict[str, Any]]) -> dict[str, int | None]:
    price_scale = None
    quantity_scale = None
    for item in filters:
        filter_type = item.get("filterType")
        if filter_type == "PRICE_FILTER":
            price_scale = _max_scale(price_scale, _decimal_scale_from_string(item.get("tickSize")))
        elif filter_type in {"LOT_SIZE", "MARKET_LOT_SIZE"}:
            quantity_scale = _max_scale(quantity_scale, _decimal_scale_from_string(item.get("stepSize")))
    return {
        "price_scale": price_scale,
        "quantity_scale": quantity_scale,
    }


def _decimal_scale_from_string(value: Any) -> int | None:
    if value in {None, ""}:
        return None
    return _decimal_scale(Decimal(str(value)))


def _max_scale(left: int | None, right: int | None) -> int | None:
    if left is None:
        return right
    if right is None:
        return left
    return max(left, right)


def _scale_decimal(value: Decimal, scale: int) -> int:
    scaled = value * (Decimal(10) ** scale)
    integral = scaled.to_integral_value()
    if scaled != integral:
        raise ValueError(f"value {value} cannot be represented exactly with scale {scale}")
    return int(integral)


def _build_integer_array(values: list[int]) -> tuple[pa.Array, str]:
    if all(MIN_INT64 <= value <= MAX_INT64 for value in values):
        return pa.array(values, type=pa.int64()), "int64"
    return pa.array([Decimal(value) for value in values], type=DECIMAL_0), "decimal128(38,0)"


def _build_scaled_array(values: list[object], storage_type: str) -> pa.Array:
    if storage_type == "int64":
        return pa.array(values, type=pa.int64())
    return pa.array([Decimal(int(value)) for value in values], type=DECIMAL_0)


def _parse_required_int(value: str, *, column_name: str, dataset_name: str) -> int:
    try:
        return int(value)
    except Exception as exc:
        raise DataValidationError(
            f"failed to parse column '{column_name}' in dataset '{dataset_name}' with value {value!r}"
        ) from exc


def _parse_required_bool(value: str, *, column_name: str, dataset_name: str) -> bool:
    normalized = value.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise DataValidationError(
        f"failed to parse column '{column_name}' in dataset '{dataset_name}' with value {value!r}"
    )


def _decimal_text_scale(value: str) -> int:
    text = value.strip()
    if "e" in text.lower():
        return _decimal_scale(Decimal(text))
    if "." not in text:
        return 0
    return len(text.split(".", 1)[1])


def _decimal_text_integer_digits(value: str) -> int:
    text = value.strip()
    if "e" in text.lower():
        normalized = format(Decimal(text).normalize(), "f")
        return _decimal_text_integer_digits(normalized)
    signless = text.lstrip("+-")
    whole, _, _ = signless.partition(".")
    whole_digits = whole.lstrip("0")
    return len(whole_digits) if whole_digits else 1


def _scale_decimal_text(value: str, scale: int) -> int:
    text = value.strip()
    if "e" in text.lower():
        return _scale_decimal(Decimal(text), scale)
    sign = -1 if text.startswith("-") else 1
    signless = text.lstrip("+-")
    whole, _, fractional = signless.partition(".")
    whole_digits = whole or "0"
    if len(fractional) > scale:
        raise DataValidationError(f"value {value!r} cannot be represented exactly with scale {scale}")
    digits = whole_digits + fractional + ("0" * (scale - len(fractional)))
    return sign * int(digits or "0")


def _needs_int64_safety_scan(max_integer_digits: int, scale: int) -> bool:
    return (max_integer_digits + scale) >= 19
