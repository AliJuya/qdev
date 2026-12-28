from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from qabyss.core.request import DataRequest
from qabyss.catalog.manifest import MonthlyArchiveManifestEntry, append_manifest_entry
from qabyss.provider.abyss_api import AbyssAPI
from qabyss.utils.paths import canonical_month_path, manifest_path, symbol_metadata_path, universe_file_path


def test_api_lists_symbols(tmp_path: Path) -> None:
    (tmp_path / "binance" / "usdm_futures" / "BTCUSDT").mkdir(parents=True)
    (tmp_path / "binance" / "usdm_futures" / "ETHUSDT").mkdir(parents=True)
    (tmp_path / "binance" / "usdm_futures" / "_manifest").mkdir(parents=True)

    api = AbyssAPI(data_root=tmp_path)
    assert api.list_symbols() == ["BTCUSDT", "ETHUSDT"]


def test_api_reads_manifest_entries(tmp_path: Path) -> None:
    entry = MonthlyArchiveManifestEntry(
        exchange="binance",
        market="usdm_futures",
        symbol="BTCUSDT",
        dataset="klines",
        source_dataset="klines",
        interval="1m",
        year=2024,
        month=1,
        source_url="https://example.invalid/file.zip",
        checksum_url="https://example.invalid/file.zip.CHECKSUM",
        raw_zip_path="raw.zip",
        checksum_path="raw.zip.CHECKSUM",
        extracted_csv_path="raw.csv",
        expected_sha256="abc",
        actual_sha256="abc",
        size_bytes=123,
        downloaded_at_utc="2026-05-07T00:00:00+00:00",
        last_modified=None,
        checksum_verified=True,
    )
    append_manifest_entry(manifest_path(root=tmp_path), entry)

    api = AbyssAPI(data_root=tmp_path)
    entries = api.manifest_entries()
    assert len(entries) == 1
    assert entries[0].symbol == "BTCUSDT"


def test_api_reads_active_universe_symbols(tmp_path: Path) -> None:
    universe_file_path("active_universe", root=tmp_path).parent.mkdir(parents=True, exist_ok=True)
    universe_file_path("active_universe", root=tmp_path).write_text(
        '{"symbols":[{"symbol":"BTCUSDT"},{"symbol":"ETHUSDT"}]}',
        encoding="utf-8",
    )
    api = AbyssAPI(data_root=tmp_path)
    assert api.active_symbols() == ["BTCUSDT", "ETHUSDT"]


def test_api_reads_symbol_metadata(tmp_path: Path) -> None:
    path = symbol_metadata_path("BTCUSDT", root=tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"symbol":"BTCUSDT","current_status":"TRADING"}', encoding="utf-8")
    api = AbyssAPI(data_root=tmp_path)
    payload = api.symbol_metadata("BTCUSDT")
    assert payload["current_status"] == "TRADING"


def test_api_emits_symbol_metadata_contract_and_universe_memberships(tmp_path: Path) -> None:
    pytest.importorskip("qsyntheke")
    path = symbol_metadata_path("BTCUSDT", root=tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        (
            '{"symbol":"BTCUSDT","current_status":"TRADING","baseAsset":"BTC","quoteAsset":"USDT",'
            '"contractType":"PERPETUAL","underlyingType":"COIN","onboardDate":1704067200000,'
            '"universe_memberships":["active_universe","historical_download"],'
            '"metadata_last_updated_at_utc":"2026-06-07T00:00:00Z"}'
        ),
        encoding="utf-8",
    )
    api = AbyssAPI(data_root=tmp_path)

    contract = api.symbol_metadata_contract("BTCUSDT")
    memberships = api.universe_membership_contracts("BTCUSDT")

    assert contract.symbol == "BTCUSDT"
    assert contract.base_asset == "BTC"
    assert contract.quote_asset == "USDT"
    assert contract.onboard_time == pd.Timestamp("2024-01-01T00:00:00Z").to_pydatetime()
    assert [membership.universe_name for membership in memberships] == ["active_universe", "historical_download"]


def test_api_reads_symbol_status_summary(tmp_path: Path) -> None:
    path = symbol_metadata_path("BTCUSDT", root=tmp_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '{"symbol":"BTCUSDT","current_status":"TRADING","is_active":true,"data_coverage":{"latest_data_timestamp":1704067319999}}',
        encoding="utf-8",
    )
    api = AbyssAPI(data_root=tmp_path)
    payload = api.symbol_status("BTCUSDT")
    assert payload["current_status"] == "TRADING"
    assert payload["is_active"] is True
    assert payload["data_coverage"]["latest_data_timestamp"] == 1704067319999


def test_api_reads_klines_as_utc_dataframe(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=3,
        quote_scale=5,
        rows=[
            {
                "open_time": 1704067200000,
                "open": 4299500,
                "high": 4300500,
                "low": 4299000,
                "close": 4300000,
                "volume": 123456,
                "close_time": 1704067259999,
                "quote_volume": 5308670200,
                "count": 42,
                "taker_buy_volume": 60000,
                "taker_buy_quote_volume": 2580000000,
                "ignore": 0,
            },
            {
                "open_time": 1704067260000,
                "open": 4300000,
                "high": 4301200,
                "low": 4299800,
                "close": 4301100,
                "volume": 1000,
                "close_time": 1704067319999,
                "quote_volume": 430110000,
                "count": 7,
                "taker_buy_volume": 500,
                "taker_buy_quote_volume": 215055000,
                "ignore": 0,
            },
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    frame = api.read_klines(
        "BTCUSDT",
        "1m",
        start="2024-01-01T00:01:00Z",
        end="2024-01-01T00:02:00Z",
    )

    assert list(frame.columns) == [
        "open_time",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "close_time",
        "quote_volume",
        "count",
        "taker_buy_volume",
        "taker_buy_quote_volume",
        "ignore",
    ]
    assert len(frame) == 1
    assert str(frame["open_time"].dtype).startswith("datetime64[")
    assert "UTC" in str(frame["open_time"].dtype)
    assert frame.iloc[0]["open_time"] == pd.Timestamp("2024-01-01T00:01:00Z")
    assert frame.iloc[0]["open"] == 43000.0
    assert frame.iloc[0]["volume"] == 1.0
    assert frame.attrs["qabyss"]["scales"]["open"] == 2


def test_api_reads_klines_scaled_int_mode_with_unified_scales(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=3,
        quote_scale=5,
        rows=[
            {
                "open_time": 1704067200000,
                "open": 100,
                "high": 110,
                "low": 90,
                "close": 105,
                "volume": 1000,
                "close_time": 1704067259999,
                "quote_volume": 105000,
                "count": 1,
                "taker_buy_volume": 500,
                "taker_buy_quote_volume": 52500,
                "ignore": 0,
            }
        ],
    )
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=2,
        price_scale=3,
        volume_scale=4,
        quote_scale=7,
        rows=[
            {
                "open_time": 1706745600000,
                "open": 1025,
                "high": 1030,
                "low": 1000,
                "close": 1020,
                "volume": 25000,
                "close_time": 1706745659999,
                "quote_volume": 25500000,
                "count": 2,
                "taker_buy_volume": 10000,
                "taker_buy_quote_volume": 10200000,
                "ignore": 0,
            }
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    frame = api.read_klines("BTCUSDT", "1m", numeric_mode="scaled_int", timestamp_mode="ms")

    assert list(frame["open"]) == [1000, 1025]
    assert list(frame["volume"]) == [10000, 25000]
    assert frame.attrs["qabyss"]["scales"]["open"] == 3
    assert frame.attrs["qabyss"]["scales"]["volume"] == 4
    assert api.available_klines_months("BTCUSDT", "1m") == ["2024-01", "2024-02"]
    assert api.locate_klines_month("BTCUSDT", "1m", 2024, 2) == canonical_month_path(
        "BTCUSDT",
        "klines",
        2024,
        2,
        interval="1m",
        root=tmp_path,
    )


def test_api_reads_klines_many_with_symbol_column(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=1704067200000,
            periods=2,
            start_close=100.0,
            end_close=101.0,
        ),
    )
    _write_kline_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=1704067200000,
            periods=2,
            start_close=200.0,
            end_close=201.0,
        ),
    )

    api = AbyssAPI(data_root=tmp_path)
    frame = api.read_klines_many(
        ["ETHUSDT", "BTCUSDT"],
        "1m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:02:00Z",
        columns=["open_time", "close"],
    )

    assert list(frame.columns) == ["open_time", "close", "symbol"]
    assert list(frame["symbol"]) == ["BTCUSDT", "ETHUSDT", "BTCUSDT", "ETHUSDT"]
    assert frame.attrs["qabyss"]["symbols_count"] == 2
    assert frame.attrs["qabyss"]["symbol_scales"]["BTCUSDT"]["close"] == 2


def test_api_reads_klines_as_contracts(tmp_path: Path) -> None:
    pytest.importorskip("qsyntheke")
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=1704067200000,
            periods=2,
            start_close=100.0,
            end_close=101.0,
        ),
    )
    _write_kline_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=1704067200000,
            periods=1,
            start_close=200.0,
            end_close=200.0,
        ),
    )

    api = AbyssAPI(data_root=tmp_path)

    single = api.read_klines_contracts(
        "BTCUSDT",
        "1m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:02:00Z",
    )
    many = api.read_klines_many_contracts(
        ["BTCUSDT", "ETHUSDT"],
        "1m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:02:00Z",
    )

    assert len(single) == 2
    assert single[0].symbol == "BTCUSDT"
    assert single[0].close == 100.0
    assert len(many) == 3
    assert {contract.symbol for contract in many} == {"BTCUSDT", "ETHUSDT"}


def test_api_generic_read_supports_request_object_and_arrow_output(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=1704067200000,
            periods=2,
            start_close=100.0,
            end_close=101.0,
        ),
    )
    _write_kline_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=1704067200000,
            periods=2,
            start_close=200.0,
            end_close=201.0,
        ),
    )

    api = AbyssAPI(data_root=tmp_path)
    request = DataRequest.from_inputs(
        dataset="klines",
        symbols=["ETHUSDT", "BTCUSDT"],
        interval="1m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:02:00Z",
        columns=["open_time", "close"],
        output="arrow",
    )

    table = api.read(request)
    assert table.column_names == ["open_time", "close", "symbol"]
    assert table.num_rows == 4
    assert str(table.schema.field("open_time").type) == "timestamp[ms, tz=UTC]"


def test_api_scan_collects_pandas_and_arrow(tmp_path: Path) -> None:
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=3,
        quote_scale=5,
        rows=[
            {
                "open_time": 1704067200000,
                "open": 4299500,
                "high": 4300500,
                "low": 4299000,
                "close": 4300000,
                "volume": 123456,
                "close_time": 1704067259999,
                "quote_volume": 5308670200,
                "count": 42,
                "taker_buy_volume": 60000,
                "taker_buy_quote_volume": 2580000000,
                "ignore": 0,
            }
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    scan = api.scan(
        dataset="klines",
        symbols="BTCUSDT",
        interval="1m",
        start="2024-01-01T00:00:00Z",
        end="2024-01-01T00:01:00Z",
        columns=["open_time", "close"],
    )

    table = scan.collect("arrow")
    assert table.column_names == ["open_time", "close"]
    frame = scan.collect("pandas")
    assert list(frame.columns) == ["open_time", "close"]
    assert frame.iloc[0]["close"] == 43000.0


def test_api_gainer_snapshot_and_history_rank_symbols(tmp_path: Path) -> None:
    start_ms = 1704067200000
    periods = 1441
    _write_kline_month(
        tmp_path,
        symbol="BTCUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=start_ms,
            periods=periods,
            start_close=100.0,
            end_close=110.0,
        ),
    )
    _write_kline_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        price_scale=2,
        volume_scale=0,
        quote_scale=2,
        rows=_build_linear_kline_rows(
            start_ms=start_ms,
            periods=periods,
            start_close=100.0,
            end_close=105.0,
        ),
    )

    api = AbyssAPI(data_root=tmp_path)
    snapshot = api.gainer_snapshot(
        timestamp="2024-01-02T00:00:00Z",
        symbols=["BTCUSDT", "ETHUSDT"],
        top_n=2,
    )

    assert list(snapshot["symbol"]) == ["BTCUSDT", "ETHUSDT"]
    assert list(snapshot["gainer_rank"]) == [1, 2]
    assert snapshot.iloc[0]["price_change_pct_24h"] > snapshot.iloc[1]["price_change_pct_24h"]
    assert snapshot.attrs["qabyss"]["view"] == "gainer_snapshot"

    history = api.gainer_history(
        start="2024-01-02T00:00:00Z",
        end="2024-01-02T00:01:00Z",
        symbols=["BTCUSDT", "ETHUSDT"],
        top_n=1,
    )

    assert len(history) == 1
    assert history.iloc[0]["symbol"] == "BTCUSDT"
    assert history.iloc[0]["gainer_rank"] == 1
    assert history.attrs["qabyss"]["view"] == "gainer_history"


def test_api_reads_agg_trades_and_generic_request(tmp_path: Path) -> None:
    _write_agg_trade_month(
        tmp_path,
        symbol="ETHUSDT",
        year=2024,
        month=1,
        price_scale=4,
        quantity_scale=1,
        rows=[
            {
                "agg_trade_id": 60988791,
                "price": 7793,
                "quantity": 240,
                "first_trade_id": 131817831,
                "last_trade_id": 131817831,
                "transact_time": 1704067203140,
                "is_buyer_maker": False,
            },
            {
                "agg_trade_id": 60988792,
                "price": 7801,
                "quantity": 125,
                "first_trade_id": 131817832,
                "last_trade_id": 131817833,
                "transact_time": 1704067204140,
                "is_buyer_maker": True,
            },
        ],
    )

    api = AbyssAPI(data_root=tmp_path)
    frame = api.read_agg_trades(
        "ETHUSDT",
        start="2024-01-01T00:00:03Z",
        end="2024-01-01T00:00:05Z",
    )

    assert list(frame.columns) == [
        "agg_trade_id",
        "price",
        "quantity",
        "first_trade_id",
        "last_trade_id",
        "transact_time",
        "is_buyer_maker",
    ]
    assert len(frame) == 2
    assert frame.iloc[0]["price"] == 0.7793
    assert frame.iloc[1]["quantity"] == 12.5
    assert frame.iloc[0]["transact_time"] == pd.Timestamp("2024-01-01T00:00:03.140000Z")
    assert frame.attrs["qabyss"]["scales"]["price"] == 4
    assert api.available_agg_trades_months("ETHUSDT") == ["2024-01"]

    request = DataRequest.from_inputs(
        dataset="agg_trades",
        symbols=["ETHUSDT"],
        start="2024-01-01T00:00:03Z",
        end="2024-01-01T00:00:05Z",
        columns=["agg_trade_id", "transact_time", "price"],
        output="arrow",
    )
    table = api.read(request)
    assert table.column_names == ["agg_trade_id", "transact_time", "price"]
    assert table.num_rows == 2
    assert str(table.schema.field("transact_time").type) == "timestamp[ms, tz=UTC]"
    assert api.locate_agg_trades_month("ETHUSDT", 2024, 1) == canonical_month_path(
        "ETHUSDT",
        "agg_trades",
        2024,
        1,
        interval=None,
        root=tmp_path,
    )


def _write_kline_month(
    root: Path,
    *,
    symbol: str,
    year: int,
    month: int,
    price_scale: int,
    volume_scale: int,
    quote_scale: int,
    rows: list[dict[str, int]],
) -> None:
    path = canonical_month_path(symbol, "klines", year, month, interval="1m", root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        b"qabyss.scale.open": str(price_scale).encode("utf-8"),
        b"qabyss.scale.high": str(price_scale).encode("utf-8"),
        b"qabyss.scale.low": str(price_scale).encode("utf-8"),
        b"qabyss.scale.close": str(price_scale).encode("utf-8"),
        b"qabyss.scale.volume": str(volume_scale).encode("utf-8"),
        b"qabyss.scale.taker_buy_volume": str(volume_scale).encode("utf-8"),
        b"qabyss.scale.quote_volume": str(quote_scale).encode("utf-8"),
        b"qabyss.scale.taker_buy_quote_volume": str(quote_scale).encode("utf-8"),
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
    table = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(table, path)


def _write_agg_trade_month(
    root: Path,
    *,
    symbol: str,
    year: int,
    month: int,
    price_scale: int,
    quantity_scale: int,
    rows: list[dict[str, int | bool]],
) -> None:
    path = canonical_month_path(symbol, "agg_trades", year, month, interval=None, root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        b"qabyss.scale.price": str(price_scale).encode("utf-8"),
        b"qabyss.scale.quantity": str(quantity_scale).encode("utf-8"),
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
    table = pa.Table.from_pylist(rows, schema=schema)
    pq.write_table(table, path)


def _build_linear_kline_rows(
    *,
    start_ms: int,
    periods: int,
    start_close: float,
    end_close: float,
    price_scale: int = 2,
    volume_raw: int = 1,
) -> list[dict[str, int]]:
    if periods <= 0:
        return []
    if periods == 1:
        close_values = [start_close]
    else:
        close_values = [
            start_close + ((end_close - start_close) * index / (periods - 1))
            for index in range(periods)
        ]

    rows: list[dict[str, int]] = []
    factor = 10**price_scale
    for index, close_value in enumerate(close_values):
        raw_price = int(round(close_value * factor))
        open_time = start_ms + (index * 60_000)
        rows.append(
            {
                "open_time": open_time,
                "open": raw_price,
                "high": raw_price,
                "low": raw_price,
                "close": raw_price,
                "volume": volume_raw,
                "close_time": open_time + 59_999,
                "quote_volume": raw_price * volume_raw,
                "count": 1,
                "taker_buy_volume": volume_raw,
                "taker_buy_quote_volume": raw_price * volume_raw,
                "ignore": 0,
            }
        )
    return rows
