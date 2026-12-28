from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from qvisus.contracts.fills import FillSnapshot
from qvisus.contracts.runs import BacktestSummary, RunArtifactSet, RunManifest
from qvisus.contracts.trades import TradeRecord
from qvisus.core.errors import AdapterError
from qvisus.core.time import parse_datetime
from qvisus.utils.numeric import to_decimal


def _nested_value(value: Any) -> Any:
    if isinstance(value, dict):
        if "amount" in value:
            return value["amount"]
        if "value" in value:
            return value["value"]
    return value


class QuantOSArtifactAdapter:
    """Normalize QuantOS run artifacts into visual contracts."""

    def load_run(self, run_dir: str | Path) -> RunArtifactSet:
        root = Path(run_dir)
        if not root.exists():
            raise AdapterError(f"run directory does not exist: {root}")

        manifest = self._load_manifest(root / "manifest.json")
        summary = self._load_summary(root / "summary.json")
        trades = tuple(self._parse_trade(row) for row in self._read_jsonl(root / "trades.jsonl"))
        fills = tuple(self._parse_fill(row, manifest=manifest) for row in self._read_jsonl(root / "fills.jsonl"))
        equity_curve = tuple(self._parse_equity_row(row) for row in self._read_jsonl(root / "equity.jsonl"))
        return RunArtifactSet(
            manifest=manifest,
            summary=summary,
            trades=trades,
            fills=fills,
            equity_curve=equity_curve,
            metadata={"run_dir": str(root)},
        )

    def load_trade(self, run_dir: str | Path, trade_id: str) -> TradeRecord:
        artifacts = self.load_run(run_dir)
        for trade in artifacts.trades:
            if isinstance(trade, TradeRecord) and trade.trade_id == trade_id:
                return trade
        raise AdapterError(f"trade not found: {trade_id}")

    @staticmethod
    def _load_manifest(path: Path) -> RunManifest:
        if not path.exists():
            raise AdapterError(f"manifest.json is required: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        return RunManifest(
            run_id=str(payload.get("run_id") or payload.get("id") or path.parent.name),
            app_name=payload.get("app_name"),
            mode=payload.get("mode"),
            data_path=payload.get("data_path"),
            config_digest=payload.get("config_digest"),
            metadata=dict(payload.get("metadata") or {}),
        )

    @staticmethod
    def _load_summary(path: Path) -> BacktestSummary | None:
        if not path.exists():
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
        starting = to_decimal(payload.get("starting_equity") or payload.get("starting_balance"), default=Decimal("0")) or Decimal("0")
        ending = to_decimal(payload.get("ending_equity"), default=starting) or starting
        pnl = to_decimal(payload.get("pnl"), default=ending - starting) or ending - starting
        return BacktestSummary(
            starting_equity=starting,
            ending_equity=ending,
            pnl=pnl,
            trade_count=int(payload.get("trade_count") or 0),
            win_count=None if payload.get("win_count") is None else int(payload["win_count"]),
            loss_count=None if payload.get("loss_count") is None else int(payload["loss_count"]),
            winrate=to_decimal(payload.get("winrate")),
            max_drawdown=to_decimal(payload.get("max_drawdown")),
            drawdown_pct=to_decimal(payload.get("drawdown_pct")),
            fees_paid=to_decimal(payload.get("fees_paid")),
            metadata={k: v for k, v in payload.items() if k not in {
                "starting_equity",
                "starting_balance",
                "ending_equity",
                "pnl",
                "trade_count",
                "win_count",
                "loss_count",
                "winrate",
                "max_drawdown",
                "drawdown_pct",
                "fees_paid",
            }},
        )

    @staticmethod
    def _read_jsonl(path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    @staticmethod
    def _parse_trade(row: dict[str, Any]) -> TradeRecord:
        return TradeRecord(
            trade_id=str(_nested_value(row.get("trade_id") or row.get("id"))),
            symbol=str(_nested_value(row["symbol"])).upper(),
            side=str(row["side"]),
            quantity=to_decimal(_nested_value(row["quantity"]), default=Decimal("0")) or Decimal("0"),
            entry_price=to_decimal(_nested_value(row["entry_price"]), default=Decimal("0")) or Decimal("0"),
            exit_price=to_decimal(_nested_value(row["exit_price"]), default=Decimal("0")) or Decimal("0"),
            entry_ts=parse_datetime(row["entry_timestamp"]),
            exit_ts=parse_datetime(row["exit_timestamp"]),
            realized_pnl=to_decimal(_nested_value(row["realized_pnl"]), default=Decimal("0")) or Decimal("0"),
            fees_paid=to_decimal(_nested_value(row["fees_paid"]), default=Decimal("0")) or Decimal("0"),
            strategy_id=None if row.get("strategy_id") is None else str(_nested_value(row["strategy_id"])),
            signal_id=None if row.get("signal_id") is None else str(_nested_value(row["signal_id"])),
            exit_reason=None if row.get("exit_reason") is None else str(row["exit_reason"]),
            metadata=dict(row.get("metadata") or {}),
        )

    @staticmethod
    def _parse_fill(row: dict[str, Any], *, manifest: RunManifest) -> FillSnapshot:
        return FillSnapshot(
            ts=parse_datetime(row["timestamp"]),
            profile_id=str(manifest.metadata.get("profile_id") or manifest.run_id),
            account_id=str(_nested_value(row.get("account_id") or manifest.metadata.get("account_id") or manifest.run_id)),
            venue=str(_nested_value(row.get("venue") or manifest.metadata.get("venue") or "unknown")),
            symbol=str(_nested_value(row["symbol"])).upper(),
            fill_id=str(_nested_value(row.get("fill_id") or row.get("id") or row.get("trade_id") or "fill")),
            order_id=None if row.get("order_id") is None else str(_nested_value(row["order_id"])),
            client_order_id=str(_nested_value(row.get("client_order_id") or row.get("order_id") or "unknown")),
            side=str(row["side"]),
            quantity=to_decimal(_nested_value(row["quantity"]), default=Decimal("0")) or Decimal("0"),
            price=to_decimal(_nested_value(row["price"]), default=Decimal("0")) or Decimal("0"),
            fee=to_decimal(_nested_value(row.get("fee") or row.get("fees_paid"))),
            fee_asset=None if row.get("fee_asset") is None else str(_nested_value(row["fee_asset"])),
            strategy_id=None if row.get("strategy_id") is None else str(_nested_value(row["strategy_id"])),
            signal_id=None if row.get("signal_id") is None else str(_nested_value(row["signal_id"])),
            metadata=dict(row.get("metadata") or {}),
        )

    @staticmethod
    def _parse_equity_row(row: dict[str, Any]) -> tuple[str, Decimal, Decimal]:
        balance = row.get("balance") or {}
        return (
            str(row["timestamp"]),
            to_decimal(_nested_value((balance.get("equity") or {}).get("amount") if isinstance(balance.get("equity"), dict) else balance.get("equity")), default=Decimal("0")) or Decimal("0"),
            to_decimal(_nested_value((balance.get("cash") or {}).get("amount") if isinstance(balance.get("cash"), dict) else balance.get("cash")), default=Decimal("0")) or Decimal("0"),
        )

