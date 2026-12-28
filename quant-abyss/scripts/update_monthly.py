from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qabyss.catalog.universe import load_universe_symbols
from qabyss.ingest.downloader import BinanceRawMonthlyDownloader, MonthlyDownloadRequest
from qabyss.utils.time import YearMonth


def iter_months(start: YearMonth, end: YearMonth):
    current = start
    while current <= end:
        yield current
        current = current.next_month()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--symbol")
    target.add_argument("--universe")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--start", required=True, help="YYYY-MM")
    parser.add_argument("--end", required=True, help="YYYY-MM")
    parser.add_argument("--interval")
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--no-extract", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    downloader = BinanceRawMonthlyDownloader(data_root=args.data_root)
    start = YearMonth.from_string(args.start)
    end = YearMonth.from_string(args.end)
    symbols = [args.symbol] if args.symbol is not None else load_universe_symbols(
        args.universe,
        root=args.data_root,
        market=args.market,
    )

    for symbol in symbols:
        for month in iter_months(start, end):
            request = MonthlyDownloadRequest(
                symbol=symbol,
                dataset=args.dataset,
                year=month.year,
                month=month.month,
                interval=args.interval,
                market=args.market,
            )
            downloader.download(request, extract=not args.no_extract)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
