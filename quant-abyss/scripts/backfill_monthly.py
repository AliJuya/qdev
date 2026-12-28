from __future__ import annotations

import argparse
import signal
import sys
import threading
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qabyss.ingest.updater import HistoricalMonthlyBackfillRunner
from qabyss.config.datasets import resolve_dataset
from qabyss.utils.time import YearMonth


_PRINT_LOCK = threading.Lock()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--interval")
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--mode", choices=("full", "download", "materialize"), default="full")
    parser.add_argument("--raw-only", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--download-workers", type=int)
    parser.add_argument("--materialize-workers", type=int)
    parser.add_argument(
        "--cleanup",
        choices=("none", "extracted", "raw_and_extracted"),
        default="none",
        help="prune intermediate files after parquet exists",
    )
    parser.add_argument("--exclude-symbol", dest="excluded_symbols", action="append", default=[])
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
            print(f"{prefix}{payload['symbol']} months={payload['month_count']} range={range_text}", flush=True)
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


def _resolve_worker_count(args: argparse.Namespace, mode: str) -> int:
    if mode == "download":
        value = args.download_workers if args.download_workers is not None else args.workers
        return max(1, value)
    if mode == "materialize":
        value = args.materialize_workers if args.materialize_workers is not None else args.workers
        return max(1, value)
    if args.download_workers is not None or args.materialize_workers is not None:
        raise SystemExit("--download-workers and --materialize-workers are only supported with --mode download/materialize")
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


def _resolve_interval_for_dataset(dataset: str, interval: str | None) -> str | None:
    definition = resolve_dataset(dataset)
    if definition.requires_interval:
        if interval is None or not str(interval).strip():
            raise SystemExit(f"--interval is required for dataset '{dataset}'")
        return str(interval).strip()
    if interval is None:
        return None
    normalized = str(interval).strip()
    return normalized or None


def main() -> int:
    args = build_parser().parse_args()
    runner = HistoricalMonthlyBackfillRunner(data_root=args.data_root)
    interval = _resolve_interval_for_dataset(args.dataset, args.interval)
    excluded_symbols = _normalize_excluded_symbols(args.excluded_symbols)
    start = YearMonth.from_string(args.start) if args.start else None
    end = YearMonth.from_string(args.end) if args.end else None
    if args.raw_only and args.mode != "full":
        raise SystemExit("--raw-only cannot be combined with --mode")
    mode = "download" if args.raw_only else args.mode
    extract = mode == "full"
    write_parquet = mode == "full"
    if mode == "download" and args.cleanup != "none":
        raise SystemExit("--cleanup is only valid for full/materialize modes")
    worker_count = _resolve_worker_count(args, mode)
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


if __name__ == "__main__":
    raise SystemExit(main())
