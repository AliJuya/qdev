from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qabyss.ingest.downloader import BinanceRawMonthlyDownloader, MonthlyDownloadRequest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--month", required=True, help="YYYY-MM")
    parser.add_argument("--interval")
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--no-extract", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    downloader = BinanceRawMonthlyDownloader(data_root=args.data_root)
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


if __name__ == "__main__":
    raise SystemExit(main())
