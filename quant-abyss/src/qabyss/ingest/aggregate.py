from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from qabyss.catalog.symbol_status import refresh_symbol_data_state
from qabyss.catalog.universe import load_universe_symbols
from qabyss.config.settings import load_settings
from qabyss.exceptions import DataValidationError
from qabyss.ingest.downloader import MonthlyDownloadRequest
from qabyss.provider.klines import discover_local_kline_months, read_klines_dataframe
from qabyss.utils.paths import canonical_month_path
from qabyss.utils.time import YearMonth


KLINE_COLUMN_ORDER = (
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
MAX_INT64 = 2**63 - 1
MIN_INT64 = -(2**63)
DECIMAL_0 = pa.decimal128(38, 0)
FIXED_INTERVAL_UNITS_MS = {
    "m": 60_000,
    "h": 3_600_000,
    "d": 86_400_000,
}
DAY_MS = 86_400_000


class AggregationMonthError(Exception):
    def __init__(self, year_month: YearMonth, cause: Exception) -> None:
        super().__init__(str(cause))
        self.year_month = year_month
        self.cause = cause


@dataclass(frozen=True)
class AggregatedKlineMonth:
    request: MonthlyDownloadRequest
    source_interval: str
    parquet_path: Path
    row_count: int
    reused_existing_file: bool


@dataclass(frozen=True)
class AggregatedKlineSymbolResult:
    symbol: str
    source_interval: str
    target_interval: str
    available_months: list[YearMonth]
    written_count: int
    reused_count: int
    successful: bool = True
    failed_month: str | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class AggregatedKlineUniverseResult:
    universe_name: str
    source_interval: str
    target_interval: str
    symbol_results: list[AggregatedKlineSymbolResult]

    @property
    def symbol_count(self) -> int:
        return len(self.symbol_results)

    @property
    def month_count(self) -> int:
        return sum(len(item.available_months) for item in self.symbol_results)

    @property
    def written_count(self) -> int:
        return sum(item.written_count for item in self.symbol_results)

    @property
    def reused_count(self) -> int:
        return sum(item.reused_count for item in self.symbol_results)

    @property
    def failed_symbol_count(self) -> int:
        return sum(0 if item.successful else 1 for item in self.symbol_results)


class KlineAggregationRunner:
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

    def aggregate_symbol(
        self,
        *,
        symbol: str,
        source_interval: str,
        target_interval: str,
        market: str = "usdm_futures",
        start: YearMonth | None = None,
        end: YearMonth | None = None,
        overwrite: bool = False,
        progress: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> AggregatedKlineSymbolResult:
        ratio, source_ms, target_ms = _validate_interval_pair(source_interval, target_interval)
        months = self._discover_source_months(
            symbol=symbol,
            source_interval=source_interval,
            market=market,
            start=start,
            end=end,
        )
        if progress is not None:
            progress(
                "symbol_start",
                {
                    "symbol": symbol.upper(),
                    "month_count": len(months),
                    "start_month": months[0].year_month.to_key() if months else None,
                    "end_month": months[-1].year_month.to_key() if months else None,
                    "source_interval": source_interval,
                    "target_interval": target_interval,
                },
            )

        written_count = 0
        reused_count = 0
        for month_index, month in enumerate(months, start=1):
            try:
                aggregated = self.aggregate_month(
                    symbol=symbol,
                    year=month.year_month.year,
                    month=month.year_month.month,
                    source_interval=source_interval,
                    target_interval=target_interval,
                    market=market,
                    overwrite=overwrite,
                    _ratio=ratio,
                    _source_ms=source_ms,
                    _target_ms=target_ms,
                )
            except Exception as exc:
                raise AggregationMonthError(month.year_month, exc) from exc
            if aggregated.reused_existing_file:
                reused_count += 1
                action = "reused"
            else:
                written_count += 1
                action = "written"
            if progress is not None:
                progress(
                    "month_complete",
                    {
                        "symbol": symbol.upper(),
                        "month_index": month_index,
                        "month_total": len(months),
                        "month": month.year_month.to_key(),
                        "source_interval": source_interval,
                        "target_interval": target_interval,
                        "action": action,
                    },
                )

        refresh_symbol_data_state(
            symbol,
            root=self.settings.data_root,
            market=market,
        )

        result = AggregatedKlineSymbolResult(
            symbol=symbol.upper(),
            source_interval=source_interval,
            target_interval=target_interval,
            available_months=[item.year_month for item in months],
            written_count=written_count,
            reused_count=reused_count,
        )
        if progress is not None:
            progress(
                "symbol_complete",
                {
                    "symbol": result.symbol,
                    "month_count": len(result.available_months),
                    "written_count": result.written_count,
                    "reused_count": result.reused_count,
                    "source_interval": source_interval,
                    "target_interval": target_interval,
                },
            )
        return result

    def aggregate_universe(
        self,
        *,
        universe_name: str,
        source_interval: str,
        target_interval: str,
        market: str = "usdm_futures",
        start: YearMonth | None = None,
        end: YearMonth | None = None,
        overwrite: bool = False,
        progress: Callable[[str, dict[str, Any]], None] | None = None,
        max_workers: int = 1,
        stop_requested: Callable[[], bool] | None = None,
    ) -> AggregatedKlineUniverseResult:
        _validate_interval_pair(source_interval, target_interval)
        symbols = load_universe_symbols(
            universe_name,
            root=self.settings.data_root,
            market=market,
        )
        if progress is not None:
            progress(
                "universe_start",
                {
                    "universe_name": universe_name,
                    "symbol_count": len(symbols),
                    "source_interval": source_interval,
                    "target_interval": target_interval,
                    "market": market,
                    "worker_count": max(1, max_workers),
                },
            )

        if max_workers <= 1:
            results: list[AggregatedKlineSymbolResult] = []
            for index, symbol in enumerate(symbols, start=1):
                if stop_requested is not None and stop_requested():
                    break
                try:
                    symbol_progress = _indexed_progress(progress, symbol_index=index, symbol_total=len(symbols))
                    results.append(
                        self.aggregate_symbol(
                            symbol=symbol,
                            source_interval=source_interval,
                            target_interval=target_interval,
                            market=market,
                            start=start,
                            end=end,
                            overwrite=overwrite,
                            progress=symbol_progress,
                        )
                    )
                except Exception as exc:
                    failed = AggregatedKlineSymbolResult(
                        symbol=symbol.upper(),
                        source_interval=source_interval,
                        target_interval=target_interval,
                        available_months=[],
                        written_count=0,
                        reused_count=0,
                        successful=False,
                        error_message=f"{type(exc).__name__}: {exc}",
                    )
                    results.append(failed)
                    if progress is not None:
                        progress(
                            "symbol_failed",
                            {
                                "symbol": failed.symbol,
                                "symbol_index": index,
                                "symbol_total": len(symbols),
                                "failed_month": failed.failed_month,
                                "written_count": failed.written_count,
                                "reused_count": failed.reused_count,
                                "source_interval": source_interval,
                                "target_interval": target_interval,
                                "error_message": failed.error_message,
                            },
                        )
            final = AggregatedKlineUniverseResult(
                universe_name=universe_name,
                source_interval=source_interval,
                target_interval=target_interval,
                symbol_results=results,
            )
            if progress is not None:
                progress(
                    "universe_complete",
                    {
                        "universe_name": universe_name,
                        "symbol_count": final.symbol_count,
                        "month_count": final.month_count,
                        "written_count": final.written_count,
                        "reused_count": final.reused_count,
                        "failed_symbol_count": final.failed_symbol_count,
                        "source_interval": source_interval,
                        "target_interval": target_interval,
                        "worker_count": 1,
                    },
                )
            return final

        results_by_index: dict[int, AggregatedKlineSymbolResult] = {}
        next_index = 0
        in_flight: dict[Future[AggregatedKlineSymbolResult], int] = {}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            def submit(index: int) -> None:
                symbol = symbols[index]
                symbol_progress = _indexed_progress(progress, symbol_index=index + 1, symbol_total=len(symbols))
                future = executor.submit(
                    self._aggregate_universe_symbol,
                    symbol=symbol,
                    source_interval=source_interval,
                    target_interval=target_interval,
                    market=market,
                    start=start,
                    end=end,
                    overwrite=overwrite,
                    progress=symbol_progress,
                )
                in_flight[future] = index

            while next_index < len(symbols) and len(in_flight) < max_workers:
                if stop_requested is not None and stop_requested():
                    break
                submit(next_index)
                next_index += 1

            while in_flight:
                done, _ = wait(in_flight.keys(), return_when=FIRST_COMPLETED)
                for completed in done:
                    index = in_flight.pop(completed)
                    results_by_index[index] = completed.result()
                    while next_index < len(symbols) and len(in_flight) < max_workers:
                        if stop_requested is not None and stop_requested():
                            break
                        submit(next_index)
                        next_index += 1

        results = [results_by_index[index] for index in sorted(results_by_index)]
        final = AggregatedKlineUniverseResult(
            universe_name=universe_name,
            source_interval=source_interval,
            target_interval=target_interval,
            symbol_results=results,
        )
        if progress is not None:
            progress(
                "universe_complete",
                {
                    "universe_name": universe_name,
                    "symbol_count": final.symbol_count,
                    "month_count": final.month_count,
                    "written_count": final.written_count,
                    "reused_count": final.reused_count,
                    "failed_symbol_count": final.failed_symbol_count,
                    "source_interval": source_interval,
                    "target_interval": target_interval,
                    "worker_count": max_workers,
                },
            )
        return final

    def aggregate_month(
        self,
        *,
        symbol: str,
        year: int,
        month: int,
        source_interval: str,
        target_interval: str,
        market: str = "usdm_futures",
        overwrite: bool = False,
        _ratio: int | None = None,
        _source_ms: int | None = None,
        _target_ms: int | None = None,
    ) -> AggregatedKlineMonth:
        ratio, source_ms, target_ms = (
            (_ratio, _source_ms, _target_ms)
            if _ratio is not None and _source_ms is not None and _target_ms is not None
            else _validate_interval_pair(source_interval, target_interval)
        )
        request = MonthlyDownloadRequest(
            symbol=symbol,
            dataset="klines",
            year=year,
            month=month,
            interval=target_interval,
            market=market,
        )
        parquet_path = canonical_month_path(
            symbol=symbol,
            dataset="klines",
            year=year,
            month=month,
            interval=target_interval,
            market=market,
            root=self.settings.data_root,
        )
        parquet_path.parent.mkdir(parents=True, exist_ok=True)
        if parquet_path.exists() and not overwrite:
            metadata = pq.read_metadata(parquet_path)
            return AggregatedKlineMonth(
                request=request,
                source_interval=source_interval,
                parquet_path=parquet_path,
                row_count=metadata.num_rows,
                reused_existing_file=True,
            )

        source_start_ms = _year_month_start_ms(YearMonth(year, month))
        source_end_ms = _year_month_start_ms(YearMonth(year, month).next_month())
        frame = read_klines_dataframe(
            root=self.settings.data_root,
            symbol=symbol,
            interval=source_interval,
            exchange=request.exchange,
            market=request.market,
            start=source_start_ms,
            end=source_end_ms,
            columns=KLINE_COLUMN_ORDER,
            timestamp_mode="ms",
            numeric_mode="scaled_int",
        )
        if frame.empty:
            raise FileNotFoundError(
                f"source klines not found for {symbol.upper()} {source_interval} {year:04d}-{month:02d}"
            )

        scale_plan = {
            column: int(frame.attrs.get("qabyss", {}).get("scales", {}).get(column, 0))
            for column in KLINE_SCALED_COLUMNS
        }
        aggregated_frame = _aggregate_scaled_klines_frame(
            frame,
            target_ms=target_ms,
            source_bar_count=ratio,
            symbol=symbol.upper(),
            source_interval=source_interval,
            target_interval=target_interval,
            year_month=YearMonth(year, month),
        )
        table = _build_aggregated_klines_table(
            aggregated_frame,
            scale_plan=scale_plan,
            request=request,
            source_interval=source_interval,
            ratio=ratio,
            compression=self.compression,
            source_year_month=YearMonth(year, month),
        )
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
        return AggregatedKlineMonth(
            request=request,
            source_interval=source_interval,
            parquet_path=parquet_path,
            row_count=table.num_rows,
            reused_existing_file=False,
        )

    def _discover_source_months(
        self,
        *,
        symbol: str,
        source_interval: str,
        market: str,
        start: YearMonth | None,
        end: YearMonth | None,
    ) -> list:
        months = discover_local_kline_months(
            root=self.settings.data_root,
            symbol=symbol.upper(),
            interval=source_interval,
            exchange="binance",
            market=market,
        )
        filtered = []
        for month in months:
            if start is not None and month.year_month < start:
                continue
            if end is not None and month.year_month > end:
                continue
            filtered.append(month)
        return filtered

    def _aggregate_universe_symbol(
        self,
        *,
        symbol: str,
        source_interval: str,
        target_interval: str,
        market: str,
        start: YearMonth | None,
        end: YearMonth | None,
        overwrite: bool,
        progress: Callable[[str, dict[str, Any]], None] | None,
    ) -> AggregatedKlineSymbolResult:
        try:
            return self.aggregate_symbol(
                symbol=symbol,
                source_interval=source_interval,
                target_interval=target_interval,
                market=market,
                start=start,
                end=end,
                overwrite=overwrite,
                progress=progress,
            )
        except Exception as exc:
            failed_month = exc.year_month.to_key() if isinstance(exc, AggregationMonthError) else None
            cause = exc.cause if isinstance(exc, AggregationMonthError) else exc
            result = AggregatedKlineSymbolResult(
                symbol=symbol.upper(),
                source_interval=source_interval,
                target_interval=target_interval,
                available_months=[],
                written_count=0,
                reused_count=0,
                successful=False,
                failed_month=failed_month,
                error_message=f"{type(cause).__name__}: {cause}",
            )
            if progress is not None:
                progress(
                    "symbol_failed",
                    {
                        "symbol": result.symbol,
                        "failed_month": result.failed_month,
                        "written_count": result.written_count,
                        "reused_count": result.reused_count,
                        "source_interval": source_interval,
                        "target_interval": target_interval,
                        "error_message": result.error_message,
                    },
                )
            return result


def _year_month_start_ms(year_month: YearMonth) -> int:
    return int(pd.Timestamp(year=year_month.year, month=year_month.month, day=1, tz="UTC").value // 1_000_000)


def _interval_to_ms(interval: str) -> int:
    if len(interval) < 2:
        raise ValueError(f"unsupported interval '{interval}'")
    unit = interval[-1]
    if unit not in FIXED_INTERVAL_UNITS_MS:
        raise ValueError(f"unsupported aggregation interval '{interval}'. only fixed m/h/d intervals are supported")
    value = int(interval[:-1])
    if value <= 0:
        raise ValueError(f"unsupported interval '{interval}'")
    return value * FIXED_INTERVAL_UNITS_MS[unit]


def _validate_interval_pair(source_interval: str, target_interval: str) -> tuple[int, int, int]:
    source_ms = _interval_to_ms(source_interval)
    target_ms = _interval_to_ms(target_interval)
    if target_ms <= source_ms:
        raise ValueError("target_interval must be larger than source_interval")
    if target_ms % source_ms != 0:
        raise ValueError("target_interval must be an integer multiple of source_interval")
    if target_ms < DAY_MS and DAY_MS % target_ms != 0:
        raise ValueError("target_interval must divide the UTC day exactly for monthly partition-safe aggregation")
    if target_ms > DAY_MS:
        raise ValueError("aggregation currently supports targets up to 1d only")
    return target_ms // source_ms, source_ms, target_ms


def _aggregate_scaled_klines_frame(
    frame: pd.DataFrame,
    *,
    target_ms: int,
    source_bar_count: int,
    symbol: str,
    source_interval: str,
    target_interval: str,
    year_month: YearMonth,
) -> pd.DataFrame:
    source = frame.copy()
    source["bucket_open"] = (source["open_time"] // target_ms) * target_ms
    grouped = source.groupby("bucket_open", sort=True)
    aggregated = grouped.agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
        quote_volume=("quote_volume", "sum"),
        count=("count", "sum"),
        taker_buy_volume=("taker_buy_volume", "sum"),
        taker_buy_quote_volume=("taker_buy_quote_volume", "sum"),
        source_bar_count=("open_time", "size"),
    ).reset_index()

    invalid = aggregated.loc[aggregated["source_bar_count"] != source_bar_count]
    if not invalid.empty:
        first_bucket_open = int(aggregated.iloc[0]["bucket_open"])
        last_bucket_open = int(aggregated.iloc[-1]["bucket_open"])
        first_open_time = int(source.iloc[0]["open_time"])
        last_close_time = int(source.iloc[-1]["close_time"])
        drop_buckets: set[int] = set()

        for _, row in invalid.iterrows():
            bucket_open = int(row["bucket_open"])
            if bucket_open == first_bucket_open and first_open_time != first_bucket_open:
                drop_buckets.add(bucket_open)
                continue
            if bucket_open == last_bucket_open and last_close_time != (bucket_open + target_ms - 1):
                drop_buckets.add(bucket_open)
                continue
            raise DataValidationError(
                f"incomplete {target_interval} bucket for {symbol} {year_month.to_key()} from {source_interval}: "
                f"bucket_open={bucket_open} source_bars={int(row['source_bar_count'])} expected={source_bar_count}"
            )

        if drop_buckets:
            aggregated = aggregated.loc[~aggregated["bucket_open"].isin(drop_buckets)].reset_index(drop=True)

    if aggregated.empty:
        raise DataValidationError(
            f"no complete {target_interval} buckets remain for {symbol} {year_month.to_key()} from {source_interval}"
        )

    aggregated = aggregated.drop(columns=["source_bar_count"])
    aggregated = aggregated.rename(columns={"bucket_open": "open_time"})
    aggregated["close_time"] = aggregated["open_time"] + target_ms - 1
    aggregated["ignore"] = 0
    return aggregated.loc[:, list(KLINE_COLUMN_ORDER)]


def _build_aggregated_klines_table(
    frame: pd.DataFrame,
    *,
    scale_plan: dict[str, int],
    request: MonthlyDownloadRequest,
    source_interval: str,
    ratio: int,
    compression: str,
    source_year_month: YearMonth,
) -> pa.Table:
    metadata = {
        b"qabyss.dataset": request.dataset.encode("utf-8"),
        b"qabyss.exchange": request.exchange.encode("utf-8"),
        b"qabyss.market": request.market.encode("utf-8"),
        b"qabyss.symbol": request.symbol.encode("utf-8"),
        b"qabyss.interval": (request.interval or "").encode("utf-8"),
        b"qabyss.year_month": f"{request.year:04d}-{request.month:02d}".encode("utf-8"),
        b"qabyss.schema_version": b"klines.v2.scaled_int",
        b"qabyss.source_interval": source_interval.encode("utf-8"),
        b"qabyss.source_year_month": source_year_month.to_key().encode("utf-8"),
        b"qabyss.aggregation_ratio": str(ratio).encode("utf-8"),
        b"qabyss.aggregation_method": b"utc_time_bucket",
        b"qabyss.compression": compression.encode("utf-8"),
        b"qabyss.open_time_min": str(int(frame["open_time"].min())).encode("utf-8"),
        b"qabyss.open_time_max": str(int(frame["open_time"].max())).encode("utf-8"),
        b"qabyss.close_time_min": str(int(frame["close_time"].min())).encode("utf-8"),
        b"qabyss.close_time_max": str(int(frame["close_time"].max())).encode("utf-8"),
    }

    columns: dict[str, pa.Array] = {
        "open_time": pa.array([int(value) for value in frame["open_time"].tolist()], type=pa.int64()),
        "close_time": pa.array([int(value) for value in frame["close_time"].tolist()], type=pa.int64()),
        "count": pa.array([int(value) for value in frame["count"].tolist()], type=pa.int32()),
        "ignore": pa.array([int(value) for value in frame["ignore"].tolist()], type=pa.int8()),
    }
    fields: dict[str, pa.Field] = {
        "open_time": pa.field("open_time", pa.int64()),
        "close_time": pa.field("close_time", pa.int64()),
        "count": pa.field("count", pa.int32()),
        "ignore": pa.field("ignore", pa.int8()),
    }

    for column_name in KLINE_SCALED_COLUMNS:
        values = [int(value) for value in frame[column_name].tolist()]
        array, storage_type = _build_integer_array(values)
        columns[column_name] = array
        fields[column_name] = pa.field(column_name, array.type)
        metadata[f"qabyss.scale.{column_name}".encode("utf-8")] = str(scale_plan[column_name]).encode("utf-8")
        metadata[f"qabyss.storage_type.{column_name}".encode("utf-8")] = storage_type.encode("utf-8")

    schema = pa.schema([fields[name] for name in KLINE_COLUMN_ORDER]).with_metadata(metadata)
    ordered_columns = {name: columns[name] for name in KLINE_COLUMN_ORDER}
    return pa.Table.from_pydict(ordered_columns, schema=schema)


def _build_integer_array(values: Iterable[int]) -> tuple[pa.Array, str]:
    materialized = [int(value) for value in values]
    if all(MIN_INT64 <= value <= MAX_INT64 for value in materialized):
        return pa.array(materialized, type=pa.int64()), "int64"
    return pa.array([Decimal(value) for value in materialized], type=DECIMAL_0), "decimal128(38,0)"


def _indexed_progress(
    callback: Callable[[str, dict[str, Any]], None] | None,
    *,
    symbol_index: int,
    symbol_total: int,
) -> Callable[[str, dict[str, Any]], None] | None:
    if callback is None:
        return None

    def emit(event: str, payload: dict[str, Any]) -> None:
        callback(
            event,
            {
                **payload,
                "symbol_index": symbol_index,
                "symbol_total": symbol_total,
            },
        )

    return emit
