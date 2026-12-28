from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Callable

from qabyss.catalog.symbol_status import refresh_symbol_data_state
from qabyss.catalog.universe import load_universe_symbols
from qabyss.config.datasets import resolve_dataset
from qabyss.ingest.downloader import (
    BinanceRawMonthlyDownloader,
    DailyDownloadRequest,
    DownloadedDailyArchive,
    DownloadedMonthlyArchive,
    MonthlyDownloadRequest,
)
from qabyss.ingest.writer import MonthlyParquetWriter, WrittenMonthlyParquet
from qabyss.sources.binance.vision import BinanceVisionClient
from qabyss.utils.paths import (
    checksum_path,
    daily_checksum_path,
    daily_extracted_csv_path,
    daily_raw_archive_path,
    dataset_root,
    extracted_csv_path,
    raw_archive_path,
)
from qabyss.utils.time import YearMonth


BackfillProgressCallback = Callable[[str, dict[str, Any]], None]
StopRequestedCallback = Callable[[], bool]
ALLOWED_CLEANUP_POLICIES = {"none", "extracted", "raw_and_extracted"}


@dataclass(frozen=True)
class SymbolBackfillResult:
    symbol: str
    available_months: tuple[YearMonth, ...]
    downloads: tuple[DownloadedMonthlyArchive, ...]
    parquet_writes: tuple[WrittenMonthlyParquet, ...]
    skipped_download_count: int = 0
    failed_month: str | None = None
    error_message: str | None = None

    @property
    def downloaded_count(self) -> int:
        return sum(1 for item in self.downloads if not item.reused_existing_file)

    @property
    def reused_count(self) -> int:
        return sum(1 for item in self.downloads if item.reused_existing_file)

    @property
    def parquet_written_count(self) -> int:
        return sum(1 for item in self.parquet_writes if not item.reused_existing_file)

    @property
    def parquet_reused_count(self) -> int:
        return sum(1 for item in self.parquet_writes if item.reused_existing_file)

    @property
    def successful(self) -> bool:
        return self.error_message is None


@dataclass(frozen=True)
class UniverseBackfillResult:
    universe_name: str
    dataset: str
    interval: str | None
    symbol_results: tuple[SymbolBackfillResult, ...]

    @property
    def symbol_count(self) -> int:
        return len(self.symbol_results)

    @property
    def archive_count(self) -> int:
        return sum(len(result.available_months) for result in self.symbol_results)

    @property
    def failed_symbol_count(self) -> int:
        return sum(1 for result in self.symbol_results if not result.successful)


class HistoricalMonthlyBackfillRunner:
    def __init__(
        self,
        data_root: Path | None = None,
        *,
        vision_client: BinanceVisionClient | None = None,
        downloader: BinanceRawMonthlyDownloader | None = None,
        writer: MonthlyParquetWriter | None = None,
    ) -> None:
        self.vision_client = vision_client or BinanceVisionClient()
        self.downloader = downloader or BinanceRawMonthlyDownloader(data_root=data_root, client=self.vision_client)
        self.writer = writer or MonthlyParquetWriter(data_root=data_root)

    def backfill_symbol(
        self,
        *,
        symbol: str,
        dataset: str,
        interval: str | None,
        market: str = "usdm_futures",
        exchange: str = "binance",
        extract: bool = False,
        write_parquet: bool = False,
        start: YearMonth | None = None,
        end: YearMonth | None = None,
        cleanup: str = "none",
        progress: BackfillProgressCallback | None = None,
        raise_on_error: bool = True,
    ) -> SymbolBackfillResult:
        if write_parquet and not extract:
            raise ValueError("write_parquet=True requires extract=True")
        if cleanup not in ALLOWED_CLEANUP_POLICIES:
            raise ValueError(f"unsupported cleanup policy '{cleanup}'")
        if cleanup != "none" and not write_parquet:
            raise ValueError("cleanup requires write_parquet=True")
        normalized_symbol = symbol.upper()
        available_months: list[YearMonth] = []
        downloads: list[DownloadedMonthlyArchive] = []
        parquet_writes: list[WrittenMonthlyParquet] = []
        skipped_download_count = 0
        failed_month: str | None = None
        try:
            available_months = self.vision_client.discover_available_monthly_archives(
                symbol=symbol,
                dataset=dataset,
                interval=interval,
                market=market,
            )
            if start is not None:
                available_months = [month for month in available_months if month >= start]
            if end is not None:
                available_months = [month for month in available_months if month <= end]

            if progress is not None:
                progress(
                    "symbol_start",
                    {
                        "symbol": normalized_symbol,
                        "dataset": dataset,
                        "interval": interval,
                        "market": market,
                        "month_total": len(available_months),
                        "month_count": len(available_months),
                        "start_month": available_months[0].to_key() if available_months else None,
                        "end_month": available_months[-1].to_key() if available_months else None,
                    "extract": extract,
                    "write_parquet": write_parquet,
                    "cleanup": cleanup,
                    "mode": "full" if write_parquet else "download",
                },
            )

            for month_index, month in enumerate(available_months, start=1):
                failed_month = month.to_key()
                request = MonthlyDownloadRequest(
                    symbol=symbol,
                    dataset=dataset,
                    year=month.year,
                    month=month.month,
                    interval=interval,
                    exchange=exchange,
                    market=market,
                )
                parquet_write: WrittenMonthlyParquet | None = None
                if write_parquet:
                    existing_parquet = self.writer.inspect_existing_month(request)
                    if existing_parquet is not None:
                        parquet_writes.append(existing_parquet)
                        skipped_download_count += 1
                        self._cleanup_month_files(
                            request,
                            remove_raw=cleanup == "raw_and_extracted",
                            remove_extracted=cleanup in {"extracted", "raw_and_extracted"},
                        )
                        if progress is not None:
                            progress(
                                "month_complete",
                                {
                                    "symbol": normalized_symbol,
                                    "dataset": dataset,
                                    "interval": interval,
                                    "market": market,
                                    "month": month.to_key(),
                                    "month_index": month_index,
                                    "month_total": len(available_months),
                                    "raw_action": "skipped",
                                    "raw_path": None,
                                    "parquet_action": "reused",
                                    "parquet_path": str(existing_parquet.parquet_path),
                                    "parquet_row_count": existing_parquet.row_count,
                                },
                            )
                        continue

                download = self.downloader.download(request, extract=extract)
                downloads.append(download)
                if write_parquet:
                    parquet_write = self.writer.write_download(download)
                    parquet_writes.append(parquet_write)
                    self._cleanup_download_artifacts(
                        download,
                        remove_raw=cleanup == "raw_and_extracted",
                        remove_extracted=cleanup in {"extracted", "raw_and_extracted"},
                    )
                if progress is not None:
                    progress(
                        "month_complete",
                        {
                            "symbol": normalized_symbol,
                            "dataset": dataset,
                            "interval": interval,
                            "market": market,
                            "month": month.to_key(),
                            "month_index": month_index,
                            "month_total": len(available_months),
                            "raw_action": "reused" if download.reused_existing_file else "downloaded",
                            "raw_path": None if getattr(download, "raw_zip_path", None) is None else str(download.raw_zip_path),
                            "parquet_action": (
                                None
                                if parquet_write is None
                                else ("reused" if parquet_write.reused_existing_file else "written")
                            ),
                            "parquet_path": (
                                None
                                if parquet_write is None or getattr(parquet_write, "parquet_path", None) is None
                                else str(parquet_write.parquet_path)
                            ),
                            "parquet_row_count": None if parquet_write is None else getattr(parquet_write, "row_count", None),
                        },
                    )
        except Exception as exc:
            result = SymbolBackfillResult(
                symbol=normalized_symbol,
                available_months=tuple(available_months),
                downloads=tuple(downloads),
                parquet_writes=tuple(parquet_writes),
                skipped_download_count=skipped_download_count,
                failed_month=failed_month,
                error_message=f"{type(exc).__name__}: {exc}",
            )
            if progress is not None:
                progress(
                    "symbol_failed",
                    {
                        "symbol": result.symbol,
                        "dataset": dataset,
                        "interval": interval,
                        "market": market,
                        "month_count": len(result.available_months),
                        "failed_month": result.failed_month,
                        "downloaded_count": result.downloaded_count,
                        "reused_count": result.reused_count,
                        "skipped_download_count": result.skipped_download_count,
                        "parquet_written_count": result.parquet_written_count,
                        "parquet_reused_count": result.parquet_reused_count,
                        "error_message": result.error_message,
                    },
                )
            if raise_on_error:
                raise
            return result

        result = SymbolBackfillResult(
            symbol=normalized_symbol,
            available_months=tuple(available_months),
            downloads=tuple(downloads),
            parquet_writes=tuple(parquet_writes),
            skipped_download_count=skipped_download_count,
        )
        if progress is not None:
            progress(
                "symbol_complete",
                {
                    "symbol": result.symbol,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "month_count": len(result.available_months),
                    "downloaded_count": result.downloaded_count,
                    "reused_count": result.reused_count,
                    "skipped_download_count": result.skipped_download_count,
                    "parquet_written_count": result.parquet_written_count,
                    "parquet_reused_count": result.parquet_reused_count,
                },
            )

        return result

    def materialize_symbol(
        self,
        *,
        symbol: str,
        dataset: str,
        interval: str | None,
        market: str = "usdm_futures",
        exchange: str = "binance",
        start: YearMonth | None = None,
        end: YearMonth | None = None,
        cleanup: str = "none",
        progress: BackfillProgressCallback | None = None,
        raise_on_error: bool = True,
    ) -> SymbolBackfillResult:
        if cleanup not in ALLOWED_CLEANUP_POLICIES:
            raise ValueError(f"unsupported cleanup policy '{cleanup}'")

        normalized_symbol = symbol.upper()
        available_months = self._discover_local_raw_months(
            symbol=normalized_symbol,
            dataset=dataset,
            interval=interval,
            market=market,
            exchange=exchange,
        )
        if start is not None:
            available_months = [month for month in available_months if month >= start]
        if end is not None:
            available_months = [month for month in available_months if month <= end]
        downloads: list[DownloadedMonthlyArchive] = []
        parquet_writes: list[WrittenMonthlyParquet] = []
        skipped_download_count = 0
        failed_month: str | None = None

        try:
            if progress is not None:
                progress(
                    "symbol_start",
                    {
                        "symbol": normalized_symbol,
                        "dataset": dataset,
                        "interval": interval,
                        "market": market,
                        "month_total": len(available_months),
                        "month_count": len(available_months),
                        "start_month": available_months[0].to_key() if available_months else None,
                        "end_month": available_months[-1].to_key() if available_months else None,
                        "extract": True,
                        "write_parquet": True,
                        "cleanup": cleanup,
                    },
                )

            for month_index, month in enumerate(available_months, start=1):
                failed_month = month.to_key()
                request = MonthlyDownloadRequest(
                    symbol=symbol,
                    dataset=dataset,
                    year=month.year,
                    month=month.month,
                    interval=interval,
                    exchange=exchange,
                    market=market,
                )

                existing_parquet = self.writer.inspect_existing_month(request)
                if existing_parquet is not None:
                    parquet_writes.append(existing_parquet)
                    skipped_download_count += 1
                    self._cleanup_month_files(
                        request,
                        remove_raw=cleanup == "raw_and_extracted",
                        remove_extracted=cleanup in {"extracted", "raw_and_extracted"},
                    )
                    if progress is not None:
                        progress(
                            "month_complete",
                            {
                                "symbol": normalized_symbol,
                                "dataset": dataset,
                                "interval": interval,
                                "market": market,
                                "month": month.to_key(),
                                "month_index": month_index,
                                "month_total": len(available_months),
                                "raw_action": "skipped",
                                "raw_path": None,
                                "parquet_action": "reused",
                                "parquet_path": str(existing_parquet.parquet_path),
                                "parquet_row_count": existing_parquet.row_count,
                            },
                        )
                    continue

                csv_path = self.downloader.extract_local_csv(request)
                local_download = self._local_download_record(
                    request,
                    extracted_path=csv_path,
                )
                downloads.append(local_download)
                parquet_write = self.writer.write_month_from_csv(request, csv_path)
                parquet_writes.append(parquet_write)
                self._cleanup_month_files(
                    request,
                    remove_raw=cleanup == "raw_and_extracted",
                    remove_extracted=cleanup in {"extracted", "raw_and_extracted"},
                )

                if progress is not None:
                    progress(
                        "month_complete",
                        {
                            "symbol": normalized_symbol,
                            "dataset": dataset,
                            "interval": interval,
                            "market": market,
                            "month": month.to_key(),
                            "month_index": month_index,
                            "month_total": len(available_months),
                            "raw_action": "reused",
                            "raw_path": str(local_download.raw_zip_path),
                            "parquet_action": "reused" if parquet_write.reused_existing_file else "written",
                            "parquet_path": str(parquet_write.parquet_path),
                            "parquet_row_count": parquet_write.row_count,
                        },
                    )
        except Exception as exc:
            result = SymbolBackfillResult(
                symbol=normalized_symbol,
                available_months=tuple(available_months),
                downloads=tuple(downloads),
                parquet_writes=tuple(parquet_writes),
                skipped_download_count=skipped_download_count,
                failed_month=failed_month,
                error_message=f"{type(exc).__name__}: {exc}",
            )
            if progress is not None:
                progress(
                    "symbol_failed",
                    {
                        "symbol": result.symbol,
                        "dataset": dataset,
                        "interval": interval,
                        "market": market,
                        "month_count": len(result.available_months),
                        "failed_month": result.failed_month,
                        "downloaded_count": result.downloaded_count,
                        "reused_count": result.reused_count,
                        "skipped_download_count": result.skipped_download_count,
                        "parquet_written_count": result.parquet_written_count,
                        "parquet_reused_count": result.parquet_reused_count,
                        "error_message": result.error_message,
                    },
                )
            if raise_on_error:
                raise
            return result

        result = SymbolBackfillResult(
            symbol=normalized_symbol,
            available_months=tuple(available_months),
            downloads=tuple(downloads),
            parquet_writes=tuple(parquet_writes),
            skipped_download_count=skipped_download_count,
        )
        if progress is not None:
            progress(
                "symbol_complete",
                {
                    "symbol": result.symbol,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "month_count": len(result.available_months),
                    "downloaded_count": result.downloaded_count,
                    "reused_count": result.reused_count,
                    "skipped_download_count": result.skipped_download_count,
                    "parquet_written_count": result.parquet_written_count,
                    "parquet_reused_count": result.parquet_reused_count,
                },
            )
        return result

    def backfill_universe(
        self,
        *,
        universe_name: str,
        dataset: str,
        interval: str | None,
        market: str = "usdm_futures",
        exchange: str = "binance",
        extract: bool = False,
        write_parquet: bool = False,
        start: YearMonth | None = None,
        end: YearMonth | None = None,
        cleanup: str = "none",
        progress: BackfillProgressCallback | None = None,
        max_workers: int = 1,
        stop_requested: StopRequestedCallback | None = None,
        excluded_symbols: tuple[str, ...] = (),
    ) -> UniverseBackfillResult:
        symbols = self._resolve_universe_symbols(
            universe_name=universe_name,
            market=market,
            excluded_symbols=excluded_symbols,
        )
        worker_count = max(1, max_workers)
        if progress is not None:
            progress(
                "universe_start",
                {
                    "universe_name": universe_name,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "symbol_count": len(symbols),
                    "extract": extract,
                    "write_parquet": write_parquet,
                    "cleanup": cleanup,
                    "start_month": None if start is None else start.to_key(),
                    "end_month": None if end is None else end.to_key(),
                    "worker_count": worker_count,
                    "mode": "full" if write_parquet else "download",
                },
            )

        if worker_count == 1 or len(symbols) <= 1:
            symbol_results = []
            for symbol_index, symbol in enumerate(symbols, start=1):
                if stop_requested is not None and stop_requested():
                    break
                result = self._backfill_universe_symbol(
                    symbol=symbol,
                    symbol_index=symbol_index,
                    symbol_total=len(symbols),
                    universe_name=universe_name,
                    dataset=dataset,
                    interval=interval,
                    market=market,
                    exchange=exchange,
                    extract=extract,
                    write_parquet=write_parquet,
                    start=start,
                    end=end,
                    cleanup=cleanup,
                    progress=progress,
                )
                symbol_results.append(result)
        else:
            symbol_results_by_index: list[SymbolBackfillResult | None] = [None] * len(symbols)
            next_symbol_index = 0
            with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix="qabyss-backfill") as executor:
                future_map = {}

                def submit_next_symbol() -> bool:
                    nonlocal next_symbol_index
                    if next_symbol_index >= len(symbols):
                        return False
                    if stop_requested is not None and stop_requested():
                        return False
                    symbol = symbols[next_symbol_index]
                    symbol_index = next_symbol_index + 1
                    future = executor.submit(
                        self._backfill_universe_symbol,
                        symbol=symbol,
                        symbol_index=symbol_index,
                        symbol_total=len(symbols),
                        universe_name=universe_name,
                        dataset=dataset,
                        interval=interval,
                        market=market,
                        exchange=exchange,
                        extract=extract,
                        write_parquet=write_parquet,
                        start=start,
                        end=end,
                        cleanup=cleanup,
                        progress=progress,
                    )
                    future_map[future] = next_symbol_index
                    next_symbol_index += 1
                    return True

                while len(future_map) < worker_count and submit_next_symbol():
                    pass

                while future_map:
                    completed_future = next(as_completed(tuple(future_map)))
                    result_index = future_map.pop(completed_future)
                    symbol_results_by_index[result_index] = completed_future.result()
                    while len(future_map) < worker_count and submit_next_symbol():
                        pass
            symbol_results = [result for result in symbol_results_by_index if result is not None]

        universe_result = UniverseBackfillResult(
            universe_name=universe_name,
            dataset=dataset,
            interval=interval,
            symbol_results=tuple(symbol_results),
        )
        if progress is not None:
            progress(
                "universe_complete",
                {
                    "universe_name": universe_name,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "symbol_count": universe_result.symbol_count,
                    "archive_count": universe_result.archive_count,
                    "worker_count": worker_count,
                    "failed_symbol_count": universe_result.failed_symbol_count,
                    "mode": "full" if write_parquet else "download",
                },
            )
        return universe_result

    def materialize_universe(
        self,
        *,
        universe_name: str,
        dataset: str,
        interval: str | None,
        market: str = "usdm_futures",
        exchange: str = "binance",
        start: YearMonth | None = None,
        end: YearMonth | None = None,
        cleanup: str = "none",
        progress: BackfillProgressCallback | None = None,
        max_workers: int = 1,
        stop_requested: StopRequestedCallback | None = None,
        excluded_symbols: tuple[str, ...] = (),
    ) -> UniverseBackfillResult:
        symbols = self._resolve_universe_symbols(
            universe_name=universe_name,
            market=market,
            excluded_symbols=excluded_symbols,
        )
        worker_count = max(1, max_workers)
        if progress is not None:
            progress(
                "universe_start",
                {
                    "universe_name": universe_name,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "symbol_count": len(symbols),
                    "extract": True,
                    "write_parquet": True,
                    "cleanup": cleanup,
                    "start_month": None if start is None else start.to_key(),
                    "end_month": None if end is None else end.to_key(),
                    "worker_count": worker_count,
                    "mode": "materialize",
                },
            )

        if worker_count == 1 or len(symbols) <= 1:
            symbol_results = []
            for symbol_index, symbol in enumerate(symbols, start=1):
                if stop_requested is not None and stop_requested():
                    break
                result = self._materialize_universe_symbol(
                    symbol=symbol,
                    symbol_index=symbol_index,
                    symbol_total=len(symbols),
                    universe_name=universe_name,
                    dataset=dataset,
                    interval=interval,
                    market=market,
                    exchange=exchange,
                    start=start,
                    end=end,
                    cleanup=cleanup,
                    progress=progress,
                )
                symbol_results.append(result)
        else:
            symbol_results_by_index: list[SymbolBackfillResult | None] = [None] * len(symbols)
            next_symbol_index = 0
            with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix="qabyss-materialize") as executor:
                future_map = {}

                def submit_next_symbol() -> bool:
                    nonlocal next_symbol_index
                    if next_symbol_index >= len(symbols):
                        return False
                    if stop_requested is not None and stop_requested():
                        return False
                    symbol = symbols[next_symbol_index]
                    symbol_index = next_symbol_index + 1
                    future = executor.submit(
                        self._materialize_universe_symbol,
                        symbol=symbol,
                        symbol_index=symbol_index,
                        symbol_total=len(symbols),
                        universe_name=universe_name,
                        dataset=dataset,
                        interval=interval,
                        market=market,
                        exchange=exchange,
                        start=start,
                        end=end,
                        cleanup=cleanup,
                        progress=progress,
                    )
                    future_map[future] = next_symbol_index
                    next_symbol_index += 1
                    return True

                while len(future_map) < worker_count and submit_next_symbol():
                    pass

                while future_map:
                    completed_future = next(as_completed(tuple(future_map)))
                    result_index = future_map.pop(completed_future)
                    symbol_results_by_index[result_index] = completed_future.result()
                    while len(future_map) < worker_count and submit_next_symbol():
                        pass
            symbol_results = [result for result in symbol_results_by_index if result is not None]

        universe_result = UniverseBackfillResult(
            universe_name=universe_name,
            dataset=dataset,
            interval=interval,
            symbol_results=tuple(symbol_results),
        )
        if progress is not None:
            progress(
                "universe_complete",
                {
                    "universe_name": universe_name,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "symbol_count": universe_result.symbol_count,
                    "archive_count": universe_result.archive_count,
                    "worker_count": worker_count,
                    "failed_symbol_count": universe_result.failed_symbol_count,
                    "mode": "materialize",
                },
            )
        return universe_result

    def _backfill_universe_symbol(
        self,
        *,
        symbol: str,
        symbol_index: int,
        symbol_total: int,
        universe_name: str,
        dataset: str,
        interval: str | None,
        market: str,
        exchange: str,
        extract: bool,
        write_parquet: bool,
        start: YearMonth | None,
        end: YearMonth | None,
        cleanup: str,
        progress: BackfillProgressCallback | None,
    ) -> SymbolBackfillResult:
        symbol_progress: BackfillProgressCallback | None = None
        if progress is not None:
            def symbol_progress(event: str, payload: dict[str, Any]) -> None:
                enriched_payload = dict(payload)
                enriched_payload.setdefault("universe_name", universe_name)
                enriched_payload.setdefault("symbol_index", symbol_index)
                enriched_payload.setdefault("symbol_total", symbol_total)
                progress(event, enriched_payload)

        return self.backfill_symbol(
            symbol=symbol,
            dataset=dataset,
            interval=interval,
            market=market,
            exchange=exchange,
            extract=extract,
            write_parquet=write_parquet,
            start=start,
            end=end,
            cleanup=cleanup,
            progress=symbol_progress,
            raise_on_error=False,
        )

    def _materialize_universe_symbol(
        self,
        *,
        symbol: str,
        symbol_index: int,
        symbol_total: int,
        universe_name: str,
        dataset: str,
        interval: str | None,
        market: str,
        exchange: str,
        start: YearMonth | None,
        end: YearMonth | None,
        cleanup: str,
        progress: BackfillProgressCallback | None,
    ) -> SymbolBackfillResult:
        symbol_progress: BackfillProgressCallback | None = None
        if progress is not None:
            def symbol_progress(event: str, payload: dict[str, Any]) -> None:
                enriched_payload = dict(payload)
                enriched_payload.setdefault("universe_name", universe_name)
                enriched_payload.setdefault("symbol_index", symbol_index)
                enriched_payload.setdefault("symbol_total", symbol_total)
                progress(event, enriched_payload)

        return self.materialize_symbol(
            symbol=symbol,
            dataset=dataset,
            interval=interval,
            market=market,
            exchange=exchange,
            start=start,
            end=end,
            cleanup=cleanup,
            progress=symbol_progress,
            raise_on_error=False,
        )

    def _discover_local_raw_months(
        self,
        *,
        symbol: str,
        dataset: str,
        interval: str | None,
        market: str,
        exchange: str,
    ) -> list[YearMonth]:
        definition = resolve_dataset(dataset)
        raw_dir = dataset_root(
            symbol=symbol,
            dataset=dataset,
            interval=interval,
            exchange=exchange,
            market=market,
            root=self.downloader.settings.data_root,
        ) / "raw"
        if not raw_dir.exists():
            return []

        if definition.requires_interval:
            if interval is None:
                raise ValueError(f"dataset '{dataset}' requires an interval")
            pattern = re.compile(
                rf"^{re.escape(symbol.upper())}-{re.escape(interval)}-(?P<year>\d{{4}})-(?P<month>\d{{2}})\.zip$"
            )
        else:
            pattern = re.compile(
                rf"^{re.escape(symbol.upper())}-{re.escape(definition.source_name)}-(?P<year>\d{{4}})-(?P<month>\d{{2}})\.zip$"
            )

        months: list[YearMonth] = []
        for path in sorted(raw_dir.glob("*.zip")):
            match = pattern.match(path.name)
            if match is None:
                continue
            months.append(YearMonth(int(match.group("year")), int(match.group("month"))))
        return sorted(set(months))

    def _resolve_universe_symbols(
        self,
        *,
        universe_name: str,
        market: str,
        excluded_symbols: tuple[str, ...] = (),
    ) -> list[str]:
        symbols = load_universe_symbols(
            universe_name,
            root=self.downloader.settings.data_root,
            market=market,
        )
        if not excluded_symbols:
            return symbols
        excluded = {str(symbol).upper() for symbol in excluded_symbols if str(symbol).strip()}
        if not excluded:
            return symbols
        return [symbol for symbol in symbols if symbol.upper() not in excluded]

    def _local_download_record(
        self,
        request: MonthlyDownloadRequest,
        *,
        extracted_path: Path | None,
    ) -> DownloadedMonthlyArchive:
        raw_path = raw_archive_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.downloader.settings.data_root,
        )
        local_checksum_path = checksum_path(
            symbol=request.symbol,
            dataset=request.dataset,
            year=request.year,
            month=request.month,
            interval=request.interval,
            exchange=request.exchange,
            market=request.market,
            root=self.downloader.settings.data_root,
        )
        return DownloadedMonthlyArchive(
            request=request,
            source_url="",
            checksum_url="",
            raw_zip_path=raw_path,
            checksum_path=local_checksum_path,
            extracted_csv_path=extracted_path,
            expected_sha256="",
            actual_sha256="",
            size_bytes=raw_path.stat().st_size if raw_path.exists() else 0,
            last_modified=None,
            reused_existing_file=True,
        )

    def _cleanup_download_artifacts(
        self,
        download: DownloadedMonthlyArchive,
        *,
        remove_raw: bool,
        remove_extracted: bool,
    ) -> None:
        self._cleanup_month_files(
            download.request,
            remove_raw=remove_raw,
            remove_extracted=remove_extracted,
        )

    def _cleanup_month_files(
        self,
        request: MonthlyDownloadRequest,
        *,
        remove_raw: bool,
        remove_extracted: bool,
    ) -> None:
        deleted_any = False
        if remove_raw:
            raw_path = raw_archive_path(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
                root=self.downloader.settings.data_root,
            )
            if raw_path.exists():
                raw_path.unlink()
                deleted_any = True
        if remove_extracted:
            csv_path = extracted_csv_path(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
                root=self.downloader.settings.data_root,
            )
            if csv_path.exists():
                csv_path.unlink()
                deleted_any = True
        if deleted_any:
            refresh_symbol_data_state(
                request.symbol,
                root=self.downloader.settings.data_root,
                exchange=request.exchange,
                market=request.market,
            )


@dataclass(frozen=True)
class SymbolDailyBackfillResult:
    symbol: str
    available_days: tuple[dt.date, ...]
    downloads: tuple[DownloadedDailyArchive, ...]
    parquet_writes: tuple[WrittenMonthlyParquet, ...]
    failed_day: str | None = None
    error_message: str | None = None

    @property
    def day_count(self) -> int:
        return len(self.available_days)

    @property
    def downloaded_count(self) -> int:
        return sum(1 for item in self.downloads if not item.reused_existing_file)

    @property
    def reused_count(self) -> int:
        return sum(1 for item in self.downloads if item.reused_existing_file)

    @property
    def parquet_written_count(self) -> int:
        return sum(1 for item in self.parquet_writes if not item.reused_existing_file)

    @property
    def parquet_reused_count(self) -> int:
        return sum(1 for item in self.parquet_writes if item.reused_existing_file)

    @property
    def successful(self) -> bool:
        return self.error_message is None


@dataclass(frozen=True)
class UniverseDailyBackfillResult:
    universe_name: str
    dataset: str
    interval: str | None
    symbol_results: tuple[SymbolDailyBackfillResult, ...]

    @property
    def symbol_count(self) -> int:
        return len(self.symbol_results)

    @property
    def day_count(self) -> int:
        return sum(result.day_count for result in self.symbol_results)

    @property
    def failed_symbol_count(self) -> int:
        return sum(1 for result in self.symbol_results if not result.successful)


class HistoricalDailyBackfillRunner:
    def __init__(
        self,
        data_root: Path | None = None,
        *,
        vision_client: BinanceVisionClient | None = None,
        downloader: BinanceRawMonthlyDownloader | None = None,
        writer: MonthlyParquetWriter | None = None,
    ) -> None:
        self.vision_client = vision_client or BinanceVisionClient()
        self.downloader = downloader or BinanceRawMonthlyDownloader(data_root=data_root, client=self.vision_client)
        self.writer = writer or MonthlyParquetWriter(data_root=data_root)

    def backfill_symbol(
        self,
        *,
        symbol: str,
        dataset: str,
        interval: str | None,
        start: dt.date,
        end: dt.date,
        market: str = "usdm_futures",
        exchange: str = "binance",
        extract: bool = True,
        write_parquet: bool = True,
        cleanup: str = "none",
        progress: BackfillProgressCallback | None = None,
        raise_on_error: bool = True,
    ) -> SymbolDailyBackfillResult:
        if start > end:
            raise ValueError("start must be on or before end")
        if write_parquet and not extract:
            raise ValueError("write_parquet=True requires extract=True")
        if cleanup not in ALLOWED_CLEANUP_POLICIES:
            raise ValueError(f"unsupported cleanup policy '{cleanup}'")
        if cleanup != "none" and not write_parquet:
            raise ValueError("cleanup requires write_parquet=True")

        normalized_symbol = symbol.upper()
        available_days: list[dt.date] = []
        downloads: list[DownloadedDailyArchive] = []
        parquet_writes: list[WrittenMonthlyParquet] = []
        failed_day: str | None = None

        try:
            available_days = [
                day
                for day in self.vision_client.discover_available_daily_archives(
                    symbol=symbol,
                    dataset=dataset,
                    interval=interval,
                    market=market,
                )
                if start <= day <= end
            ]
            if progress is not None:
                progress(
                    "symbol_start",
                    {
                        "symbol": normalized_symbol,
                        "dataset": dataset,
                        "interval": interval,
                        "market": market,
                        "day_total": len(available_days),
                        "day_count": len(available_days),
                        "start_day": available_days[0].isoformat() if available_days else None,
                        "end_day": available_days[-1].isoformat() if available_days else None,
                        "extract": extract,
                        "write_parquet": write_parquet,
                        "cleanup": cleanup,
                        "mode": "daily_full" if write_parquet else "daily_download",
                    },
                )

            month_to_csvs: dict[YearMonth, list[Path]] = {}
            month_to_requests: dict[YearMonth, list[DailyDownloadRequest]] = {}
            for day_index, day in enumerate(available_days, start=1):
                failed_day = day.isoformat()
                request = DailyDownloadRequest(
                    symbol=symbol,
                    dataset=dataset,
                    year=day.year,
                    month=day.month,
                    day=day.day,
                    interval=interval,
                    exchange=exchange,
                    market=market,
                )
                download = self.downloader.download_daily(request, extract=extract)
                downloads.append(download)
                year_month = YearMonth(day.year, day.month)
                month_to_requests.setdefault(year_month, []).append(request)
                if download.extracted_csv_path is not None:
                    month_to_csvs.setdefault(year_month, []).append(download.extracted_csv_path)
                if progress is not None:
                    progress(
                        "day_complete",
                        {
                            "symbol": normalized_symbol,
                            "dataset": dataset,
                            "interval": interval,
                            "market": market,
                            "day": day.isoformat(),
                            "day_index": day_index,
                            "day_total": len(available_days),
                            "raw_action": "reused" if download.reused_existing_file else "downloaded",
                            "raw_path": str(download.raw_zip_path),
                            "extracted_path": None if download.extracted_csv_path is None else str(download.extracted_csv_path),
                        },
                    )

            if write_parquet:
                for year_month, csv_paths in sorted(month_to_csvs.items()):
                    month_request = MonthlyDownloadRequest(
                        symbol=symbol,
                        dataset=dataset,
                        year=year_month.year,
                        month=year_month.month,
                        interval=interval,
                        exchange=exchange,
                        market=market,
                    )
                    parquet_write = self.writer.merge_month_from_csvs(
                        month_request,
                        csv_paths,
                        source_label=f"daily-merge:{normalized_symbol}:{year_month.to_key()}",
                    )
                    parquet_writes.append(parquet_write)
                    for day_request in month_to_requests.get(year_month, []):
                        self._cleanup_daily_files(
                            day_request,
                            remove_raw=cleanup == "raw_and_extracted",
                            remove_extracted=cleanup in {"extracted", "raw_and_extracted"},
                        )
                    if progress is not None:
                        progress(
                            "month_complete",
                            {
                                "symbol": normalized_symbol,
                                "dataset": dataset,
                                "interval": interval,
                                "market": market,
                                "month": year_month.to_key(),
                                "parquet_action": "reused" if parquet_write.reused_existing_file else "written",
                                "parquet_path": str(parquet_write.parquet_path),
                                "parquet_row_count": parquet_write.row_count,
                                "merged_days": len(csv_paths),
                            },
                        )
        except Exception as exc:
            result = SymbolDailyBackfillResult(
                symbol=normalized_symbol,
                available_days=tuple(available_days),
                downloads=tuple(downloads),
                parquet_writes=tuple(parquet_writes),
                failed_day=failed_day,
                error_message=f"{type(exc).__name__}: {exc}",
            )
            if progress is not None:
                progress(
                    "symbol_failed",
                    {
                        "symbol": result.symbol,
                        "dataset": dataset,
                        "interval": interval,
                        "market": market,
                        "day_count": len(result.available_days),
                        "failed_day": result.failed_day,
                        "downloaded_count": result.downloaded_count,
                        "reused_count": result.reused_count,
                        "parquet_written_count": result.parquet_written_count,
                        "parquet_reused_count": result.parquet_reused_count,
                        "error_message": result.error_message,
                    },
                )
            if raise_on_error:
                raise
            return result

        result = SymbolDailyBackfillResult(
            symbol=normalized_symbol,
            available_days=tuple(available_days),
            downloads=tuple(downloads),
            parquet_writes=tuple(parquet_writes),
        )
        if progress is not None:
            progress(
                "symbol_complete",
                {
                    "symbol": result.symbol,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "day_count": len(result.available_days),
                    "downloaded_count": result.downloaded_count,
                    "reused_count": result.reused_count,
                    "parquet_written_count": result.parquet_written_count,
                    "parquet_reused_count": result.parquet_reused_count,
                },
            )
        return result

    def backfill_universe(
        self,
        *,
        universe_name: str,
        dataset: str,
        interval: str | None,
        start: dt.date,
        end: dt.date,
        market: str = "usdm_futures",
        exchange: str = "binance",
        extract: bool = True,
        write_parquet: bool = True,
        cleanup: str = "none",
        progress: BackfillProgressCallback | None = None,
        max_workers: int = 1,
        stop_requested: StopRequestedCallback | None = None,
    ) -> UniverseDailyBackfillResult:
        symbols = load_universe_symbols(universe_name, root=self.downloader.settings.data_root, market=market)
        worker_count = max(1, max_workers)
        if progress is not None:
            progress(
                "universe_start",
                {
                    "universe_name": universe_name,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "symbol_count": len(symbols),
                    "extract": extract,
                    "write_parquet": write_parquet,
                    "cleanup": cleanup,
                    "start_day": start.isoformat(),
                    "end_day": end.isoformat(),
                    "worker_count": worker_count,
                    "mode": "daily_full" if write_parquet else "daily_download",
                },
            )

        if worker_count == 1 or len(symbols) <= 1:
            symbol_results = []
            for symbol_index, symbol in enumerate(symbols, start=1):
                if stop_requested is not None and stop_requested():
                    break
                symbol_results.append(
                    self._backfill_universe_symbol(
                        symbol=symbol,
                        symbol_index=symbol_index,
                        symbol_total=len(symbols),
                        universe_name=universe_name,
                        dataset=dataset,
                        interval=interval,
                        start=start,
                        end=end,
                        market=market,
                        exchange=exchange,
                        extract=extract,
                        write_parquet=write_parquet,
                        cleanup=cleanup,
                        progress=progress,
                    )
                )
        else:
            symbol_results_by_index: list[SymbolDailyBackfillResult | None] = [None] * len(symbols)
            next_symbol_index = 0
            with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix="qabyss-daily-backfill") as executor:
                future_map = {}

                def submit_next_symbol() -> bool:
                    nonlocal next_symbol_index
                    if next_symbol_index >= len(symbols):
                        return False
                    if stop_requested is not None and stop_requested():
                        return False
                    symbol = symbols[next_symbol_index]
                    symbol_index = next_symbol_index + 1
                    future = executor.submit(
                        self._backfill_universe_symbol,
                        symbol=symbol,
                        symbol_index=symbol_index,
                        symbol_total=len(symbols),
                        universe_name=universe_name,
                        dataset=dataset,
                        interval=interval,
                        start=start,
                        end=end,
                        market=market,
                        exchange=exchange,
                        extract=extract,
                        write_parquet=write_parquet,
                        cleanup=cleanup,
                        progress=progress,
                    )
                    future_map[future] = next_symbol_index
                    next_symbol_index += 1
                    return True

                while len(future_map) < worker_count and submit_next_symbol():
                    pass

                while future_map:
                    completed_future = next(as_completed(tuple(future_map)))
                    result_index = future_map.pop(completed_future)
                    symbol_results_by_index[result_index] = completed_future.result()
                    while len(future_map) < worker_count and submit_next_symbol():
                        pass
            symbol_results = [result for result in symbol_results_by_index if result is not None]

        universe_result = UniverseDailyBackfillResult(
            universe_name=universe_name,
            dataset=dataset,
            interval=interval,
            symbol_results=tuple(symbol_results),
        )
        if progress is not None:
            progress(
                "universe_complete",
                {
                    "universe_name": universe_name,
                    "dataset": dataset,
                    "interval": interval,
                    "market": market,
                    "symbol_count": universe_result.symbol_count,
                    "day_count": universe_result.day_count,
                    "worker_count": worker_count,
                    "failed_symbol_count": universe_result.failed_symbol_count,
                    "mode": "daily_full" if write_parquet else "daily_download",
                },
            )
        return universe_result

    def _backfill_universe_symbol(
        self,
        *,
        symbol: str,
        symbol_index: int,
        symbol_total: int,
        universe_name: str,
        dataset: str,
        interval: str | None,
        start: dt.date,
        end: dt.date,
        market: str,
        exchange: str,
        extract: bool,
        write_parquet: bool,
        cleanup: str,
        progress: BackfillProgressCallback | None,
    ) -> SymbolDailyBackfillResult:
        symbol_progress: BackfillProgressCallback | None = None
        if progress is not None:
            def symbol_progress(event: str, payload: dict[str, Any]) -> None:
                enriched_payload = dict(payload)
                enriched_payload.setdefault("universe_name", universe_name)
                enriched_payload.setdefault("symbol_index", symbol_index)
                enriched_payload.setdefault("symbol_total", symbol_total)
                progress(event, enriched_payload)

        return self.backfill_symbol(
            symbol=symbol,
            dataset=dataset,
            interval=interval,
            start=start,
            end=end,
            market=market,
            exchange=exchange,
            extract=extract,
            write_parquet=write_parquet,
            cleanup=cleanup,
            progress=symbol_progress,
            raise_on_error=False,
        )

    def _cleanup_daily_files(
        self,
        request: DailyDownloadRequest,
        *,
        remove_raw: bool,
        remove_extracted: bool,
    ) -> None:
        deleted_any = False
        if remove_raw:
            raw_path = daily_raw_archive_path(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                day=request.day,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
                root=self.downloader.settings.data_root,
            )
            checksum_file = daily_checksum_path(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                day=request.day,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
                root=self.downloader.settings.data_root,
            )
            if raw_path.exists():
                raw_path.unlink()
                deleted_any = True
            if checksum_file.exists():
                checksum_file.unlink()
                deleted_any = True
        if remove_extracted:
            csv_path = daily_extracted_csv_path(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                day=request.day,
                interval=request.interval,
                exchange=request.exchange,
                market=request.market,
                root=self.downloader.settings.data_root,
            )
            if csv_path.exists():
                csv_path.unlink()
                deleted_any = True
        if deleted_any:
            refresh_symbol_data_state(
                request.symbol,
                root=self.downloader.settings.data_root,
                exchange=request.exchange,
                market=request.market,
            )
