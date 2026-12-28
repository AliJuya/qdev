from __future__ import annotations

import argparse
import datetime as dt
import signal
import sys
import threading
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qabyss.ingest.updater import HistoricalDailyBackfillRunner


_PRINT_LOCK = threading.Lock()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--interval", required=True)
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--raw-only", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument(
        "--cleanup",
        choices=("none", "extracted", "raw_and_extracted"),
        default="none",
        help="prune daily raw/extracted files after monthly parquet merge",
    )
    return parser


def _print_progress(event: str, payload: dict[str, Any]) -> None:
    with _PRINT_LOCK:
        if event == "universe_start":
            print(
                f"[universe] {payload['universe_name']} symbols={payload['symbol_count']} "
                f"dataset={payload['dataset']} interval={payload['interval']} market={payload['market']} "
                f"days={payload['start_day']} -> {payload['end_day']} "
                f"mode={payload.get('mode', 'daily_full')} workers={payload.get('worker_count', 1)}",
                flush=True,
            )
            return

        if event == "symbol_start":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            print(
                f"{prefix}{payload['symbol']} days={payload['day_count']} "
                f"range={payload.get('start_day') or 'none'} -> {payload.get('end_day') or 'none'}",
                flush=True,
            )
            return

        if event == "day_complete":
            print(
                f"  [{payload['symbol']} {payload['day_index']}/{payload['day_total']} {payload['day']}] "
                f"raw={payload['raw_action']}",
                flush=True,
            )
            return

        if event == "month_complete":
            print(
                f"  [{payload['symbol']} month={payload['month']}] parquet={payload['parquet_action']} "
                f"rows={payload.get('parquet_row_count')} merged_days={payload.get('merged_days')}",
                flush=True,
            )
            return

        if event == "symbol_complete":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            print(
                f"{prefix}{payload['symbol']} done days={payload['day_count']} "
                f"raw:new={payload['downloaded_count']} reused={payload['reused_count']} "
                f"parquet:new={payload['parquet_written_count']} reused={payload['parquet_reused_count']}",
                flush=True,
            )
            return

        if event == "symbol_failed":
            prefix = ""
            if "symbol_index" in payload and "symbol_total" in payload:
                prefix = f"[{payload['symbol_index']}/{payload['symbol_total']}] "
            print(
                f"{prefix}{payload['symbol']} FAILED day={payload.get('failed_day') or 'unknown'} "
                f"raw:new={payload['downloaded_count']} reused={payload['reused_count']} "
                f"parquet:new={payload['parquet_written_count']} reused={payload['parquet_reused_count']} "
                f"error={payload['error_message']}",
                flush=True,
            )
            return

        if event == "universe_complete":
            print(
                f"[universe] {payload['universe_name']} done symbols={payload['symbol_count']} "
                f"days={payload['day_count']} failures={payload.get('failed_symbol_count', 0)} "
                f"workers={payload.get('worker_count', 1)}",
                flush=True,
            )


def _progress_callback(quiet: bool) -> Callable[[str, dict[str, Any]], None] | None:
    if quiet:
        return None
    return _print_progress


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


def main() -> int:
    args = build_parser().parse_args()
    runner = HistoricalDailyBackfillRunner(data_root=args.data_root)
    start = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end)
    progress = _progress_callback(args.quiet)
    stop_event, previous_sigint_handler = _install_graceful_sigint_handler(args.quiet)
    try:
        if args.symbol is not None:
            result = runner.backfill_symbol(
                symbol=args.symbol,
                dataset=args.dataset,
                interval=args.interval,
                market=args.market,
                start=start,
                end=end,
                extract=not args.raw_only,
                write_parquet=not args.raw_only,
                cleanup=args.cleanup,
                progress=progress,
            )
            print(
                result.symbol,
                result.day_count,
                result.downloaded_count,
                result.reused_count,
                result.parquet_written_count,
                result.parquet_reused_count,
            )
            return 0

        result = runner.backfill_universe(
            universe_name=args.universe,
            dataset=args.dataset,
            interval=args.interval,
            market=args.market,
            start=start,
            end=end,
            extract=not args.raw_only,
            write_parquet=not args.raw_only,
            cleanup=args.cleanup,
            progress=progress,
            max_workers=max(1, args.workers),
            stop_requested=stop_event.is_set,
        )
        for symbol_result in result.symbol_results:
            if symbol_result.successful:
                print(
                    symbol_result.symbol,
                    symbol_result.day_count,
                    symbol_result.downloaded_count,
                    symbol_result.reused_count,
                    symbol_result.parquet_written_count,
                    symbol_result.parquet_reused_count,
                )
            else:
                print(
                    symbol_result.symbol,
                    "FAILED",
                    symbol_result.failed_day or "unknown",
                    symbol_result.downloaded_count,
                    symbol_result.reused_count,
                    symbol_result.parquet_written_count,
                    symbol_result.parquet_reused_count,
                    symbol_result.error_message,
                )
        return 0 if result.failed_symbol_count == 0 else 1
    finally:
        _restore_sigint_handler(previous_sigint_handler)


if __name__ == "__main__":
    raise SystemExit(main())
