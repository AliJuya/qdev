from __future__ import annotations

import argparse
import signal
import threading
from pathlib import Path
from typing import Any, Callable

from qabyss.catalog.universe import load_universe_symbols
from qabyss.config.datasets import resolve_dataset
from qabyss.ingest.aggregate import KlineAggregationRunner
from qabyss.ingest.downloader import BinanceRawMonthlyDownloader, MonthlyDownloadRequest
from qabyss.ingest.updater import HistoricalMonthlyBackfillRunner
from qabyss.provider.abyss_api import AbyssAPI
from qabyss.utils.time import YearMonth


_PRINT_LOCK = threading.Lock()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="qabyss")
    subparsers = parser.add_subparsers(dest="command", required=True)

    download = subparsers.add_parser("download-monthly")
    target = download.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    download.add_argument("--dataset", required=True)
    download.add_argument("--month", required=True, help="YYYY-MM")
    download.add_argument("--interval")
    download.add_argument("--market", default="usdm_futures")
    download.add_argument("--data-root", type=Path)
    download.add_argument("--no-extract", action="store_true")

    backfill = subparsers.add_parser("backfill-monthly")
    target = backfill.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    backfill.add_argument("--dataset", required=True)
    backfill.add_argument("--interval")
    backfill.add_argument("--market", default="usdm_futures")
    backfill.add_argument("--data-root", type=Path)
    backfill.add_argument("--start")
    backfill.add_argument("--end")
    backfill.add_argument("--mode", choices=("full", "download", "materialize"), default="full")
    backfill.add_argument("--raw-only", action="store_true")
    backfill.add_argument("--quiet", action="store_true")
    backfill.add_argument("--workers", type=int, default=8)
    backfill.add_argument("--download-workers", type=int)
    backfill.add_argument("--materialize-workers", type=int)
    backfill.add_argument(
        "--cleanup",
        choices=("none", "extracted", "raw_and_extracted"),
        default="none",
        help="prune intermediate files after parquet exists",
    )
    backfill.add_argument("--exclude-symbol", dest="excluded_symbols", action="append", default=[])

    aggregate = subparsers.add_parser("aggregate-klines")
    target = aggregate.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    aggregate.add_argument("--source-interval", required=True)
    aggregate.add_argument("--target-interval", required=True)
    aggregate.add_argument("--market", default="usdm_futures")
    aggregate.add_argument("--data-root", type=Path)
    aggregate.add_argument("--start")
    aggregate.add_argument("--end")
    aggregate.add_argument("--quiet", action="store_true")
    aggregate.add_argument("--workers", type=int, default=8)
    aggregate.add_argument("--overwrite", action="store_true")

    export_ranked = subparsers.add_parser("export-ranked-klines")
    selection = export_ranked.add_mutually_exclusive_group(required=True)
    selection.add_argument("--universe")
    selection.add_argument("--symbols", nargs="+")
    scope = export_ranked.add_mutually_exclusive_group(required=True)
    scope.add_argument("--date", help="UTC date to export, e.g. 2025-01-10")
    scope.add_argument("--timestamp", help="UTC timestamp for a ranked snapshot export")
    export_ranked.add_argument("--interval", required=True)
    export_ranked.add_argument("--market", default="usdm_futures")
    export_ranked.add_argument("--data-root", type=Path)
    export_ranked.add_argument("--output-dir", type=Path, required=True)
    export_ranked.add_argument("--format", choices=("parquet", "csv"), default="parquet")
    export_ranked.add_argument("--top-n", type=int)
    export_ranked.add_argument("--min-coverage-ratio", type=float, default=0.98)
    export_ranked.add_argument("--anchor-timestamp")
    export_ranked.add_argument("--columns", nargs="+")
    export_ranked.add_argument("--timestamp-mode", choices=("datetime", "ms"), default="datetime")
    export_ranked.add_argument("--numeric-mode", choices=("float64", "decimal", "scaled_int"), default="float64")
    export_ranked.add_argument("--overwrite", action="store_true")

    return parser


def _print_backfill_progress(event: str, payload: dict[str, Any]) -> None:
    with _PRINT_LOCK:
        if event == "universe_start":
            print(
                f"[universe] {payload['universe_name']} symbols={payload['symbol_count']} "
                f"dataset={payload['dataset']} interval={payload['interval']} market={payload['market']} "
                f"mode={payload.get('mode', 'full')} workers={payload.get('worker_count', 1)}",
                flush=True,
            )
            return

        if event == "symbol_start":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            range_text = "no archive months"
            if payload["month_count"]:
                range_text = f"{payload['start_month']} -> {payload['end_month']}"
            print(
                f"{prefix}{payload['symbol']} months={payload['month_count']} range={range_text}",
                flush=True,
            )
            return

        if event == "month_complete":
            parquet_action = payload["parquet_action"]
            parquet_text = "" if parquet_action is None else f" parquet={parquet_action}"
            print(
                f"  [{payload['symbol']} {payload['month_index']}/{payload['month_total']} {payload['month']}] "
                f"raw={payload['raw_action']}{parquet_text}",
                flush=True,
            )
            return

        if event == "symbol_complete":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            print(
                f"{prefix}{payload['symbol']} done months={payload['month_count']} "
                f"raw:new={payload['downloaded_count']} reused={payload['reused_count']} skipped={payload.get('skipped_download_count', 0)} "
                f"parquet:new={payload['parquet_written_count']} reused={payload['parquet_reused_count']}",
                flush=True,
            )
            return

        if event == "symbol_failed":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            failed_month = payload.get("failed_month") or "unknown"
            print(
                f"{prefix}{payload['symbol']} FAILED month={failed_month} "
                f"raw:new={payload['downloaded_count']} reused={payload['reused_count']} skipped={payload.get('skipped_download_count', 0)} "
                f"parquet:new={payload['parquet_written_count']} reused={payload['parquet_reused_count']} "
                f"error={payload['error_message']}",
                flush=True,
            )
            return

        if event == "universe_complete":
            print(
                f"[universe] {payload['universe_name']} done symbols={payload['symbol_count']} "
                f"archives={payload['archive_count']} failures={payload.get('failed_symbol_count', 0)} "
                f"workers={payload.get('worker_count', 1)}",
                flush=True,
            )


def _progress_callback(quiet: bool) -> Callable[[str, dict[str, Any]], None] | None:
    if quiet:
        return None
    return _print_backfill_progress


def _print_aggregate_progress(event: str, payload: dict[str, Any]) -> None:
    with _PRINT_LOCK:
        if event == "universe_start":
            print(
                f"[aggregate] {payload['universe_name']} symbols={payload['symbol_count']} "
                f"{payload['source_interval']}->{payload['target_interval']} market={payload['market']} "
                f"workers={payload.get('worker_count', 1)}",
                flush=True,
            )
            return

        if event == "symbol_start":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            range_text = "no source months"
            if payload["month_count"]:
                range_text = f"{payload['start_month']} -> {payload['end_month']}"
            print(
                f"{prefix}{payload['symbol']} months={payload['month_count']} "
                f"{payload['source_interval']}->{payload['target_interval']} range={range_text}",
                flush=True,
            )
            return

        if event == "month_complete":
            print(
                f"  [{payload['symbol']} {payload['month_index']}/{payload['month_total']} {payload['month']}] "
                f"{payload['source_interval']}->{payload['target_interval']} action={payload['action']}",
                flush=True,
            )
            return

        if event == "symbol_complete":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            print(
                f"{prefix}{payload['symbol']} done months={payload['month_count']} "
                f"written={payload['written_count']} reused={payload['reused_count']} "
                f"{payload['source_interval']}->{payload['target_interval']}",
                flush=True,
            )
            return

        if event == "symbol_failed":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            print(
                f"{prefix}{payload['symbol']} FAILED month={payload.get('failed_month') or 'unknown'} "
                f"written={payload['written_count']} reused={payload['reused_count']} "
                f"{payload['source_interval']}->{payload['target_interval']} "
                f"error={payload['error_message']}",
                flush=True,
            )
            return

        if event == "universe_complete":
            print(
                f"[aggregate] {payload['universe_name']} done symbols={payload['symbol_count']} "
                f"months={payload['month_count']} written={payload['written_count']} reused={payload['reused_count']} "
                f"failures={payload.get('failed_symbol_count', 0)} "
                f"{payload['source_interval']}->{payload['target_interval']} workers={payload.get('worker_count', 1)}",
                flush=True,
            )


def _aggregate_progress_callback(quiet: bool) -> Callable[[str, dict[str, Any]], None] | None:
    if quiet:
        return None
    return _print_aggregate_progress


def _install_graceful_sigint_handler(quiet: bool) -> tuple[threading.Event, Callable[[int, Any], None] | int | None]:
    stop_event = threading.Event()
    previous_handler = signal.getsignal(signal.SIGINT)

    def handle_sigint(signum: int, frame: Any) -> None:
        if not stop_event.is_set():
            stop_event.set()
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            if not quiet:
                with _PRINT_LOCK:
                    print(
                        "[interrupt] stop requested; finishing in-flight symbol work and exiting before new symbols start",
                        flush=True,
                    )
        return

    signal.signal(signal.SIGINT, handle_sigint)
    return stop_event, previous_handler


def _restore_sigint_handler(previous_handler: Callable[[int, Any], None] | int | None) -> None:
    signal.signal(signal.SIGINT, previous_handler)


def _resolve_worker_count(args: argparse.Namespace, mode: str, parser: argparse.ArgumentParser) -> int:
    if mode == "download":
        value = args.download_workers if args.download_workers is not None else args.workers
        return max(1, value)
    if mode == "materialize":
        value = args.materialize_workers if args.materialize_workers is not None else args.workers
        return max(1, value)
    if args.download_workers is not None or args.materialize_workers is not None:
        parser.error("--download-workers and --materialize-workers are only supported with --mode download/materialize")
    return max(1, args.workers)


def _normalize_excluded_symbols(values: list[str] | None) -> tuple[str, ...]:
    if not values:
        return ()
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        symbol = str(value).strip().upper()
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        normalized.append(symbol)
    return tuple(normalized)


def _resolve_interval_for_dataset(
    *,
    dataset: str,
    interval: str | None,
    parser: argparse.ArgumentParser,
) -> str | None:
    definition = resolve_dataset(dataset)
    if definition.requires_interval:
        if interval is None or not str(interval).strip():
            parser.error(f"--interval is required for dataset '{dataset}'")
        return str(interval).strip()
    if interval is None:
        return None
    normalized = str(interval).strip()
    return normalized or None


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "download-monthly":
        downloader = BinanceRawMonthlyDownloader(data_root=args.data_root)
        if args.symbol is not None:
            request = MonthlyDownloadRequest.from_string(
                symbol=args.symbol,
                dataset=args.dataset,
                year_month=args.month,
                interval=args.interval,
            )
            request = MonthlyDownloadRequest(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                interval=request.interval,
                market=args.market,
            )
            result = downloader.download(request, extract=not args.no_extract)
            print(result.raw_zip_path)
            return 0

        symbols = load_universe_symbols(
            args.universe,
            root=args.data_root,
            market=args.market,
        )
        for symbol in symbols:
            request = MonthlyDownloadRequest.from_string(
                symbol=symbol,
                dataset=args.dataset,
                year_month=args.month,
                interval=args.interval,
            )
            request = MonthlyDownloadRequest(
                symbol=request.symbol,
                dataset=request.dataset,
                year=request.year,
                month=request.month,
                interval=request.interval,
                market=args.market,
            )
            result = downloader.download(request, extract=not args.no_extract)
            print(result.raw_zip_path)
        return 0

    if args.command == "backfill-monthly":
        runner = HistoricalMonthlyBackfillRunner(data_root=args.data_root)
        interval = _resolve_interval_for_dataset(dataset=args.dataset, interval=args.interval, parser=parser)
        excluded_symbols = _normalize_excluded_symbols(args.excluded_symbols)
        start = YearMonth.from_string(args.start) if args.start else None
        end = YearMonth.from_string(args.end) if args.end else None
        if args.raw_only and args.mode != "full":
            parser.error("--raw-only cannot be combined with --mode")
        mode = "download" if args.raw_only else args.mode
        extract = mode == "full"
        write_parquet = mode == "full"
        if mode == "download" and args.cleanup != "none":
            parser.error("--cleanup is only valid for full/materialize modes")
        worker_count = _resolve_worker_count(args, mode, parser)
        progress = _progress_callback(args.quiet)
        stop_event, previous_sigint_handler = _install_graceful_sigint_handler(args.quiet)
        try:
            if args.symbol is not None:
                if mode == "materialize":
                    result = runner.materialize_symbol(
                        symbol=args.symbol,
                        dataset=args.dataset,
                        interval=interval,
                        market=args.market,
                        start=start,
                        end=end,
                        cleanup=args.cleanup,
                        progress=progress,
                    )
                else:
                    result = runner.backfill_symbol(
                        symbol=args.symbol,
                        dataset=args.dataset,
                        interval=interval,
                        market=args.market,
                        extract=extract,
                        write_parquet=write_parquet,
                        start=start,
                        end=end,
                        cleanup=args.cleanup,
                        progress=progress,
                    )
                print(
                    result.symbol,
                    len(result.available_months),
                    result.downloaded_count,
                    result.reused_count,
                    getattr(result, "skipped_download_count", 0),
                    result.parquet_written_count,
                    result.parquet_reused_count,
                )
                return 0

            if mode == "materialize":
                universe_kwargs: dict[str, Any] = {}
                if excluded_symbols:
                    universe_kwargs["excluded_symbols"] = excluded_symbols
                result = runner.materialize_universe(
                    universe_name=args.universe,
                    dataset=args.dataset,
                    interval=interval,
                    market=args.market,
                    start=start,
                    end=end,
                    cleanup=args.cleanup,
                    progress=progress,
                    max_workers=worker_count,
                    stop_requested=stop_event.is_set,
                    **universe_kwargs,
                )
            else:
                universe_kwargs = {}
                if excluded_symbols:
                    universe_kwargs["excluded_symbols"] = excluded_symbols
                result = runner.backfill_universe(
                    universe_name=args.universe,
                    dataset=args.dataset,
                    interval=interval,
                    market=args.market,
                    extract=extract,
                    write_parquet=write_parquet,
                    start=start,
                    end=end,
                    cleanup=args.cleanup,
                    progress=progress,
                    max_workers=worker_count,
                    stop_requested=stop_event.is_set,
                    **universe_kwargs,
                )
            for symbol_result in result.symbol_results:
                if getattr(symbol_result, "successful", True):
                    print(
                        symbol_result.symbol,
                        len(symbol_result.available_months),
                        symbol_result.downloaded_count,
                        symbol_result.reused_count,
                        getattr(symbol_result, "skipped_download_count", 0),
                        symbol_result.parquet_written_count,
                        symbol_result.parquet_reused_count,
                    )
                else:
                    print(
                        symbol_result.symbol,
                        "FAILED",
                        symbol_result.failed_month or "unknown",
                        symbol_result.downloaded_count,
                        symbol_result.reused_count,
                        getattr(symbol_result, "skipped_download_count", 0),
                        symbol_result.parquet_written_count,
                        symbol_result.parquet_reused_count,
                        symbol_result.error_message,
                    )
            return 0 if getattr(result, "failed_symbol_count", 0) == 0 else 1
        finally:
            _restore_sigint_handler(previous_sigint_handler)

    if args.command == "aggregate-klines":
        runner = KlineAggregationRunner(data_root=args.data_root)
        start = YearMonth.from_string(args.start) if args.start else None
        end = YearMonth.from_string(args.end) if args.end else None
        progress = _aggregate_progress_callback(args.quiet)
        stop_event, previous_sigint_handler = _install_graceful_sigint_handler(args.quiet)
        try:
            if args.symbol is not None:
                result = runner.aggregate_symbol(
                    symbol=args.symbol,
                    source_interval=args.source_interval,
                    target_interval=args.target_interval,
                    market=args.market,
                    start=start,
                    end=end,
                    overwrite=args.overwrite,
                    progress=progress,
                )
                print(
                    result.symbol,
                    len(result.available_months),
                    result.written_count,
                    result.reused_count,
                    result.source_interval,
                    result.target_interval,
                )
                return 0

            result = runner.aggregate_universe(
                universe_name=args.universe,
                source_interval=args.source_interval,
                target_interval=args.target_interval,
                market=args.market,
                start=start,
                end=end,
                overwrite=args.overwrite,
                progress=progress,
                max_workers=max(1, args.workers),
                stop_requested=stop_event.is_set,
            )
            for symbol_result in result.symbol_results:
                if symbol_result.successful:
                    print(
                        symbol_result.symbol,
                        len(symbol_result.available_months),
                        symbol_result.written_count,
                        symbol_result.reused_count,
                        symbol_result.source_interval,
                        symbol_result.target_interval,
                    )
                else:
                    print(
                        symbol_result.symbol,
                        "FAILED",
                        symbol_result.failed_month or "unknown",
                        symbol_result.written_count,
                        symbol_result.reused_count,
                        symbol_result.source_interval,
                        symbol_result.target_interval,
                        symbol_result.error_message,
                    )
            return 0 if result.failed_symbol_count == 0 else 1
        finally:
            _restore_sigint_handler(previous_sigint_handler)

    if args.command == "export-ranked-klines":
        api = AbyssAPI(data_root=args.data_root, market=args.market)
        if args.date is not None:
            result = api.export_ranked_day(
                date=args.date,
                output_dir=args.output_dir,
                universe=args.universe or "historical_download",
                symbols=args.symbols,
                interval=args.interval,
                top_n=args.top_n,
                min_coverage_ratio=args.min_coverage_ratio,
                output_format=args.format,
                columns=args.columns,
                timestamp_mode=args.timestamp_mode,
                numeric_mode=args.numeric_mode,
                anchor_timestamp=args.anchor_timestamp,
                overwrite=args.overwrite,
            )
        else:
            if args.anchor_timestamp is not None:
                parser.error("--anchor-timestamp is only valid with --date")
            if args.columns is not None:
                parser.error("--columns is only valid with --date")
            if args.timestamp_mode != "datetime":
                parser.error("--timestamp-mode is only valid with --date")
            if args.numeric_mode != "float64":
                parser.error("--numeric-mode is only valid with --date")
            result = api.export_ranked_snapshot(
                timestamp=args.timestamp,
                output_dir=args.output_dir,
                universe=args.universe or "historical_download",
                symbols=args.symbols,
                interval=args.interval,
                top_n=args.top_n,
                min_coverage_ratio=args.min_coverage_ratio,
                output_format=args.format,
                overwrite=args.overwrite,
            )
        print(
            f"[export] {result.view} symbols={result.exported_symbol_count} "
            f"interval={result.interval} format={result.format} output_dir={result.output_dir}",
            flush=True,
        )
        print(f"[export] ranking={result.ranking_path}", flush=True)
        print(f"[export] manifest={result.manifest_path}", flush=True)
        return 0

    parser.error(f"unknown command: {args.command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
