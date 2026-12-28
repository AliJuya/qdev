from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from qabyss.catalog.symbol_status import load_symbol_metadata
from qabyss.ingest.aggregate import KlineAggregationRunner
from qabyss.provider.abyss_api import AbyssAPI
from qabyss.utils.paths import canonical_month_path, universe_file_path


def test_kline_aggregation_runner_writes_5m_and_api_reads_it(tmp_path: Path) -> None:
    _write_source_1m_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=_sample_1m_rows(),
    )

    runner = KlineAggregationRunner(data_root=tmp_path)
    result = runner.aggregate_symbol(
        symbol="BTCUSDT",
        source_interval="1m",
        target_interval="5m",
    )

    assert result.written_count == 1
    assert result.reused_count == 0

    target_path = canonical_month_path("BTCUSDT", "klines", 2024, 1, interval="5m", root=tmp_path)
    assert target_path.exists()

    metadata = pq.read_metadata(target_path).schema.to_arrow_schema().metadata or {}
    assert metadata[b"qabyss.interval"] == b"5m"
    assert metadata[b"qabyss.source_interval"] == b"1m"
    assert metadata[b"qabyss.aggregation_ratio"] == b"5"

    api = AbyssAPI(data_root=tmp_path)
    frame = api.read_klines(
        "BTCUSDT",
        "5m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:10:00Z",
    )

    assert len(frame) == 2
    assert frame.iloc[0]["open"] == 100.0
    assert frame.iloc[0]["high"] == 104.5
    assert frame.iloc[0]["low"] == 99.5
    assert frame.iloc[0]["close"] == 104.25
    assert frame.iloc[0]["volume"] == 15.0
    assert frame.iloc[0]["count"] == 15
    assert frame.iloc[1]["open"] == 105.0
    assert frame.iloc[1]["close"] == 109.25
    assert api.available_klines_months("BTCUSDT", "5m") == ["2024-01"]

    symbol_meta = load_symbol_metadata("BTCUSDT", root=tmp_path)
    interval_state = symbol_meta["local_datasets"]["klines"]["intervals"]["5m"]
    assert interval_state["parquet_month_count"] == 1
    assert interval_state["latest_parquet_month"] == "2024-01"
    assert symbol_meta["data_coverage"]["datasets_present"] == ["klines"]


def test_kline_aggregation_runner_reuses_existing_target_month(tmp_path: Path) -> None:
    _write_source_1m_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=_sample_1m_rows(),
    )

    runner = KlineAggregationRunner(data_root=tmp_path)
    first = runner.aggregate_symbol(
        symbol="BTCUSDT",
        source_interval="1m",
        target_interval="5m",
    )
    second = runner.aggregate_symbol(
        symbol="BTCUSDT",
        source_interval="1m",
        target_interval="5m",
    )

    assert first.written_count == 1
    assert second.written_count == 0
    assert second.reused_count == 1


def test_kline_aggregation_runner_rejects_invalid_interval_pair(tmp_path: Path) -> None:
    runner = KlineAggregationRunner(data_root=tmp_path)
    with pytest.raises(ValueError):
        runner.aggregate_symbol(
            symbol="BTCUSDT",
            source_interval="3m",
            target_interval="5m",
        )


def test_kline_aggregation_runner_drops_trailing_partial_edge_bucket(tmp_path: Path) -> None:
    rows = _sample_1m_rows()
    rows.append(
        {
            "open_time": rows[-1]["open_time"] + 60_000,
            "open": 11_000,
            "high": 11_000,
            "low": 11_000,
            "close": 11_000,
            "volume": 1,
            "close_time": rows[-1]["close_time"] + 60_000,
            "quote_volume": 11_000,
            "count": 1,
            "taker_buy_volume": 1,
            "taker_buy_quote_volume": 11_000,
            "ignore": 0,
        }
    )
    _write_source_1m_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=rows,
    )

    runner = KlineAggregationRunner(data_root=tmp_path)
    result = runner.aggregate_symbol(
        symbol="BTCUSDT",
        source_interval="1m",
        target_interval="5m",
    )

    assert result.written_count == 1
    api = AbyssAPI(data_root=tmp_path)
    frame = api.read_klines("BTCUSDT", "5m", start="2024-01-01T00:00:00Z", end="2024-01-01T00:15:00Z")
    assert len(frame) == 2


def test_kline_aggregation_runner_aggregates_universe(tmp_path: Path) -> None:
    _write_source_1m_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        rows=_sample_1m_rows(),
    )
    _write_source_1m_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        rows=_sample_1m_rows(base_price_raw=20_000),
    )
    universe_file_path("historical_download_universe", root=tmp_path).parent.mkdir(parents=True, exist_ok=True)
    universe_file_path("historical_download_universe", root=tmp_path).write_text(
        '{"symbols":[{"symbol":"BTCUSDT"},{"symbol":"ETHUSDT"}]}',
        encoding="utf-8",
    )

    runner = KlineAggregationRunner(data_root=tmp_path)
    result = runner.aggregate_universe(
        universe_name="historical_download",
        source_interval="1m",
        target_interval="5m",
        max_workers=2,
    )

    assert result.symbol_count == 2
    assert result.written_count == 2
    assert result.failed_symbol_count == 0


def _write_source_1m_month(
    root: Path,
    *,
    symbol: str,
    year: int,
    month: int,
    rows: list[dict[str, int]],
) -> None:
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
        b"qabyss.schema_version": b"klines.v2.scaled_int",
        b"qabyss.open_time_min": str(rows[0]["open_time"]).encode("utf-8"),
        b"qabyss.open_time_max": str(rows[-1]["open_time"]).encode("utf-8"),
        b"qabyss.close_time_min": str(rows[0]["close_time"]).encode("utf-8"),
        b"qabyss.close_time_max": str(rows[-1]["close_time"]).encode("utf-8"),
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


def _sample_1m_rows(*, base_price_raw: int = 10_000) -> list[dict[str, int]]:
    rows: list[dict[str, int]] = []
    start_ms = 1704067200000
    for index in range(10):
        open_raw = base_price_raw + (index * 100)
        high_raw = open_raw + 50
        low_raw = open_raw - 50
        close_raw = open_raw + 25
        volume = index + 1
        taker_buy_volume = index
        rows.append(
            {
                "open_time": start_ms + (index * 60_000),
                "open": open_raw,
                "high": high_raw,
                "low": low_raw,
                "close": close_raw,
                "volume": volume,
                "close_time": start_ms + (index * 60_000) + 59_999,
                "quote_volume": close_raw * volume,
                "count": volume,
                "taker_buy_volume": taker_buy_volume,
                "taker_buy_quote_volume": close_raw * taker_buy_volume,
                "ignore": 0,
            }
        )
    return rows
