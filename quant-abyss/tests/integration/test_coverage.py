from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from qabyss.exceptions import DataValidationError
from qabyss.provider.abyss_api import AbyssAPI
from qabyss.utils.paths import canonical_month_path


def test_kline_coverage_symbol_detects_missing_rows_and_months(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=[
            _kline_row(1704067200000, 10000),
            _kline_row(1704067320000, 10100),
        ],
    )
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=3,
        rows=[_kline_row(1709251200000, 10200)],
    )

    api = AbyssAPI(data_root=tmp_path)
    payload = api.coverage.symbol(
        "BTCUSDT",
        dataset="klines",
        interval="1m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:03:00Z",
    )

    assert payload["months_present"] == ["2024-01"]
    assert payload["expected_rows"] == 3
    assert payload["actual_rows"] == 2
    assert payload["missing_rows"] == 1
    assert payload["duplicate_rows"] == 0
    assert payload["coverage_ratio"] == pytest.approx(2 / 3)
    assert payload["is_complete"] is False
    assert api.coverage.missing_months(
        "BTCUSDT",
        dataset="klines",
        interval="1m",
        start="2024-01-01T00:00:00Z",
        end="2024-03-31T23:59:59Z",
    ) == ["2024-02"]


def test_kline_coverage_summary_and_matrix_include_missing_symbol(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=[
            _kline_row(1704067200000, 10000),
            _kline_row(1704067260000, 10100),
            _kline_row(1704067320000, 10200),
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    matrix = api.coverage.matrix(
        dataset="klines",
        interval="1m",
        symbols=["BTCUSDT", "ETHUSDT"],
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:03:00Z",
    )

    assert list(matrix["symbol"]) == ["BTCUSDT", "ETHUSDT"]
    assert list(matrix["actual_rows"]) == [3, 0]
    assert matrix.iloc[0]["coverage_ratio"] == pytest.approx(1.0)
    assert matrix.iloc[1]["coverage_ratio"] == pytest.approx(0.0)

    summary = api.coverage.summary(
        dataset="klines",
        interval="1m",
        symbols=["BTCUSDT", "ETHUSDT"],
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:03:00Z",
    )
    assert summary["symbols_requested"] == 2
    assert summary["symbols_with_data"] == 1
    assert summary["symbols_without_data"] == 1
    assert summary["coverage_ratio_mean"] == pytest.approx(0.5)
    assert summary["complete_symbols"] == 1


def test_kline_coverage_assert_complete_raises_on_gap(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=[
            _kline_row(1704067200000, 10000),
            _kline_row(1704067320000, 10100),
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    with pytest.raises(DataValidationError):
        api.coverage.assert_complete(
            dataset="klines",
            interval="1m",
            symbols=["BTCUSDT"],
            start="2024-01-01T00:00:00Z",
            end="2024-01-01T00:03:00Z",
        )


def test_agg_trade_coverage_symbol_reports_presence_without_ratio(tmp_path: Path) -> None:
    _write_agg_trade_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        rows=[
            {
                "agg_trade_id": 1,
                "price": 7793,
                "quantity": 240,
                "first_trade_id": 11,
                "last_trade_id": 11,
                "transact_time": 1704067203140,
                "is_buyer_maker": False,
            },
            {
                "agg_trade_id": 2,
                "price": 7801,
                "quantity": 125,
                "first_trade_id": 12,
                "last_trade_id": 13,
                "transact_time": 1704067204140,
                "is_buyer_maker": True,
            },
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    payload = api.coverage.symbol(
        "ETHUSDT",
        dataset="agg_trades",
        start="2024-01-01T00:00:03Z",
        end="2024-01-01T00:00:05Z",
    )

    assert payload["months_present"] == ["2024-01"]
    assert payload["actual_rows"] == 2
    assert payload["coverage_ratio"] is None
    assert payload["is_complete"] is None


def _write_kline_month(root: Path, *, symbol: str, year: int, month: int, rows: list[dict[str, int]]) -> None:
    path = canonical_month_path(symbol, "klines", year, month, interval="1m", root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        b"qabyss.scale.open": b"2",
        b"qabyss.scale.high": b"2",
        b"qabyss.scale.low": b"2",
        b"qabyss.scale.close": b"2",
        b"qabyss.scale.volume": b"0",
        b"qabyss.scale.taker_buy_volume": b"0",
        b"qabyss.scale.quote_volume": b"2",
        b"qabyss.scale.taker_buy_quote_volume": b"2",
        b"qabyss.open_time_min": str(min(row["open_time"] for row in rows)).encode("utf-8"),
        b"qabyss.open_time_max": str(max(row["open_time"] for row in rows)).encode("utf-8"),
    }
    schema = pa.schema(
        [
            pa.field("open_time", pa.int64()),
            pa.field("open", pa.int64()),
            pa.field("high", pa.int64()),
            pa.field("low", pa.int64()),
            pa.field("close", pa.int64()),
            pa.field("volume", pa.int64()),
            pa.field("close_time", pa.int64()),
            pa.field("quote_volume", pa.int64()),
            pa.field("count", pa.int32()),
            pa.field("taker_buy_volume", pa.int64()),
            pa.field("taker_buy_quote_volume", pa.int64()),
            pa.field("ignore", pa.int8()),
        ]
    ).with_metadata(metadata)
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)


def _write_agg_trade_month(root: Path, *, symbol: str, year: int, month: int, rows: list[dict[str, int | bool]]) -> None:
    path = canonical_month_path(symbol, "agg_trades", year, month, interval=None, root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        b"qabyss.scale.price": b"4",
        b"qabyss.scale.quantity": b"1",
        b"qabyss.time_column": b"transact_time",
        b"qabyss.time_min": str(min(int(row["transact_time"]) for row in rows)).encode("utf-8"),
        b"qabyss.time_max": str(max(int(row["transact_time"]) for row in rows)).encode("utf-8"),
    }
    schema = pa.schema(
        [
            pa.field("agg_trade_id", pa.int64()),
            pa.field("price", pa.int64()),
            pa.field("quantity", pa.int64()),
            pa.field("first_trade_id", pa.int64()),
            pa.field("last_trade_id", pa.int64()),
            pa.field("transact_time", pa.int64()),
            pa.field("is_buyer_maker", pa.bool_()),
        ]
    ).with_metadata(metadata)
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)


def _kline_row(open_time: int, close_raw: int) -> dict[str, int]:
    return {
        "open_time": open_time,
        "open": close_raw,
        "high": close_raw,
        "low": close_raw,
        "close": close_raw,
        "volume": 1,
        "close_time": open_time + 59_999,
        "quote_volume": close_raw,
        "count": 1,
        "taker_buy_volume": 1,
        "taker_buy_quote_volume": close_raw,
        "ignore": 0,
    }
