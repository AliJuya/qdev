from decimal import Decimal

from qbridge.contracts.balances import BalanceSnapshot
from qbridge.live_smoke import build_parser, to_jsonable


def test_live_smoke_parser_defaults_to_summary() -> None:
    args = build_parser().parse_args([])
    assert args.command == "summary"
    assert args.symbol == "ETHUSDT"
    assert args.limit == 20


def test_live_smoke_parser_handles_history_arguments() -> None:
    args = build_parser().parse_args(
        [
            "order-history",
            "--symbol",
            "BTCUSDT",
            "--limit",
            "50",
            "--start-time",
            "2026-05-25T00:00:00Z",
            "--no-protection",
        ]
    )
    assert args.command == "order-history"
    assert args.symbol == "BTCUSDT"
    assert args.limit == 50
    assert args.start_time == "2026-05-25T00:00:00Z"
    assert args.no_protection is True


def test_to_jsonable_converts_models_and_decimals() -> None:
    payload = {
        "balance": BalanceSnapshot(
            account_id="main",
            venue="binance_usdm",
            asset="USDT",
            wallet_balance="10.5",
            available_balance="9.5",
        ),
        "value": Decimal("1.25"),
    }
    rendered = to_jsonable(payload)
    assert rendered["balance"]["asset"] == "USDT"
    assert rendered["value"] == "1.25"
