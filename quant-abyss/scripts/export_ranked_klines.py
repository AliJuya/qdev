from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from qabyss.provider.abyss_api import AbyssAPI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--universe")
    selection.add_argument("--symbols", nargs="+")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--date")
    scope.add_argument("--timestamp")
    parser.add_argument("--interval", required=True)
    parser.add_argument("--market", default="usdm_futures")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--format", choices=("parquet", "csv"), default="parquet")
    parser.add_argument("--top-n", type=int)
    parser.add_argument("--min-coverage-ratio", type=float, default=0.98)
    parser.add_argument("--anchor-timestamp")
    parser.add_argument("--columns", nargs="+")
    parser.add_argument("--timestamp-mode", choices=("datetime", "ms"), default="datetime")
    parser.add_argument("--numeric-mode", choices=("float64", "decimal", "scaled_int"), default="float64")
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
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
            raise SystemExit("--anchor-timestamp is only valid with --date")
        if args.columns is not None:
            raise SystemExit("--columns is only valid with --date")
        if args.timestamp_mode != "datetime":
            raise SystemExit("--timestamp-mode is only valid with --date")
        if args.numeric_mode != "float64":
            raise SystemExit("--numeric-mode is only valid with --date")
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


if __name__ == "__main__":
    raise SystemExit(main())
