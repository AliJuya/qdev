from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qabyss.catalog.exchange_info import build_exchange_info_snapshot


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--date", dest="as_of_date")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    result = build_exchange_info_snapshot(
        root=args.data_root,
        market=args.market,
        as_of_date=args.as_of_date,
    )
    print(result.raw_path)
    print(result.normalized_path)
    print(result.symbol_count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
