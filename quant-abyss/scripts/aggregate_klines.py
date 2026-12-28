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

from qabyss.ingest.aggregate import KlineAggregationRunner
from qabyss.utils.time import YearMonth


_PRINT_LOCK = threading.Lock()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    parser.add_argument("--source-interval", required=True)
    parser.add_argument("--target-interval", required=True)
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def _print_progress(event: str, payload: dict[str, Any]) -> None:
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
    runner = KlineAggregationRunner(data_root=args.data_root)
    start = YearMonth.from_string(args.start) if args.start else None
    end = YearMonth.from_string(args.end) if args.end else None
    progress = _progress_callback(args.quiet)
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


if __name__ == "__main__":
    raise SystemExit(main())
