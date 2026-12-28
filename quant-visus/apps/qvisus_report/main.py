from __future__ import annotations

import argparse

from qvisus.api import render_backtest_run, render_dashboard_config, render_trade


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="QuantVisus static report renderer")
    subparsers = parser.add_subparsers(dest="command", required=True)

    backtest = subparsers.add_parser("backtest")
    backtest.add_argument("run_dir")
    backtest.add_argument("--output", required=True)
    backtest.add_argument("--theme", default="dark")

    trade = subparsers.add_parser("trade")
    trade.add_argument("run_dir")
    trade.add_argument("trade_id")
    trade.add_argument("market_path")
    trade.add_argument("--output", required=True)
    trade.add_argument("--theme", default="dark")

    config = subparsers.add_parser("config")
    config.add_argument("config_path")
    config.add_argument("--output", required=True)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "backtest":
        render_backtest_run(args.run_dir, output_path=args.output, theme=args.theme)
    elif args.command == "trade":
        render_trade(args.run_dir, trade_id=args.trade_id, market_path=args.market_path, output_path=args.output, theme=args.theme)
    else:
        render_dashboard_config(args.config_path, output_path=args.output)


if __name__ == "__main__":
    main()

