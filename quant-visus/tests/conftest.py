from __future__ import annotations

import json
from pathlib import Path

import pytest


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


@pytest.fixture
def sample_run_dir(tmp_path: Path) -> Path:
    run_dir = tmp_path / "run_001"
    run_dir.mkdir()
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "run_id": "run_001",
                "app_name": "backtester",
                "mode": "backtest",
                "data_path": "data/sample.csv",
                "config_digest": "abc123",
                "metadata": {"venue": "sim", "account_id": "acct-01"},
            }
        ),
        encoding="utf-8",
    )
    (run_dir / "summary.json").write_text(
        json.dumps(
            {
                "starting_equity": "10000",
                "ending_equity": "10250",
                "pnl": "250",
                "trade_count": 1,
                "max_drawdown": "75",
                "drawdown_pct": "0.75",
                "fees_paid": "4.5",
            }
        ),
        encoding="utf-8",
    )
    _write_jsonl(
        run_dir / "trades.jsonl",
        [
            {
                "trade_id": "T-001",
                "symbol": "BTCUSDT",
                "side": "LONG",
                "quantity": "0.5",
                "entry_price": "100",
                "exit_price": "110",
                "entry_timestamp": "2026-01-01T00:00:00+00:00",
                "exit_timestamp": "2026-01-01T01:00:00+00:00",
                "realized_pnl": {"amount": "50", "currency": "USD"},
                "fees_paid": {"amount": "4.5", "currency": "USD"},
                "strategy_id": "trend",
                "signal_id": "SIG-1",
                "exit_reason": "target",
                "metadata": {"note": "winner"},
            }
        ],
    )
    _write_jsonl(
        run_dir / "fills.jsonl",
        [
            {
                "timestamp": "2026-01-01T00:00:00+00:00",
                "symbol": "BTCUSDT",
                "side": "BUY",
                "quantity": "0.5",
                "price": "100",
                "fee": "2.0",
                "order_id": "ORD-1",
                "client_order_id": "CID-1",
                "metadata": {"phase": "entry"},
            }
        ],
    )
    _write_jsonl(
        run_dir / "equity.jsonl",
        [
            {
                "timestamp": "2026-01-01T00:00:00+00:00",
                "balance": {
                    "equity": {"amount": "10000", "currency": "USD"},
                    "cash": {"amount": "10000", "currency": "USD"},
                },
            },
            {
                "timestamp": "2026-01-01T01:00:00+00:00",
                "balance": {
                    "equity": {"amount": "10250", "currency": "USD"},
                    "cash": {"amount": "10250", "currency": "USD"},
                },
            },
        ],
    )
    return run_dir


@pytest.fixture
def sample_market_csv(tmp_path: Path) -> Path:
    path = tmp_path / "candles.csv"
    path.write_text(
        "\n".join(
            [
                "timestamp,symbol,timeframe,open,high,low,close,volume",
                "2026-01-01T00:00:00+00:00,BTCUSDT,5m,99,101,98,100,10",
                "2026-01-01T00:05:00+00:00,BTCUSDT,5m,100,106,99,105,12",
                "2026-01-01T00:10:00+00:00,BTCUSDT,5m,105,111,104,110,11",
            ]
        ),
        encoding="utf-8",
    )
    return path

