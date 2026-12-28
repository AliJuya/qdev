from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from qvisus.contracts.market import Candle, MarketFrame
from qvisus.core.errors import AdapterError
from qvisus.core.time import parse_datetime
from qvisus.utils.numeric import to_decimal


class FileMarketAdapter:
    """Load market candles from CSV, JSON, or JSONL files."""

    def load_market_frame(
        self,
        path: str | Path,
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
    ) -> MarketFrame:
        file_path = Path(path)
        if not file_path.exists():
            raise AdapterError(f"market file does not exist: {file_path}")
        suffix = file_path.suffix.lower()
        if suffix == ".csv":
            rows = self._load_csv(file_path)
        elif suffix == ".jsonl":
            rows = self._load_jsonl(file_path)
        elif suffix == ".json":
            rows = self._load_json(file_path)
        else:
            raise AdapterError(f"unsupported market file type: {suffix}")

        if not rows:
            raise AdapterError(f"market file is empty: {file_path}")

        inferred_symbol = symbol or str(rows[0].get("symbol") or rows[0].get("pair") or "UNKNOWN")
        inferred_timeframe = timeframe or str(rows[0].get("timeframe") or rows[0].get("interval") or "unknown")
        candles = tuple(self._row_to_candle(row) for row in rows)
        return MarketFrame(
            symbol=inferred_symbol.upper(),
            timeframe=inferred_timeframe,
            candles=candles,
            metadata={"source_path": str(file_path)},
        )

    @staticmethod
    def _load_csv(path: Path) -> list[dict[str, Any]]:
        with path.open("r", encoding="utf-8", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]

    @staticmethod
    def _load_jsonl(path: Path) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    @staticmethod
    def _load_json(path: Path) -> list[dict[str, Any]]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return [dict(row) for row in payload]
        if isinstance(payload, dict) and isinstance(payload.get("candles"), list):
            return [dict(row) for row in payload["candles"]]
        raise AdapterError(f"unsupported market json payload: {path}")

    @staticmethod
    def _row_to_candle(row: dict[str, Any]) -> Candle:
        timestamp = row.get("ts") or row.get("timestamp") or row.get("open_time")
        if timestamp is None:
            raise AdapterError("market row is missing ts/timestamp/open_time")
        open_value = to_decimal(row.get("open") or row.get("o") or row.get("close") or row.get("c"), default=to_decimal("0")) or to_decimal("0")
        high_value = to_decimal(row.get("high") or row.get("h") or row.get("close") or row.get("c"), default=open_value) or open_value
        low_value = to_decimal(row.get("low") or row.get("l") or row.get("close") or row.get("c"), default=open_value) or open_value
        close_value = to_decimal(row.get("close") or row.get("c"), default=open_value) or open_value
        return Candle(
            ts=parse_datetime(str(timestamp)),
            open=open_value,
            high=high_value,
            low=low_value,
            close=close_value,
            volume=to_decimal(row.get("volume") or row.get("v")),
        )
