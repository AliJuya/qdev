from pathlib import Path

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI


def test_api_exports_ranked_day_parquet_files(tmp_path: Path) -> None:
    start_ms = 1704067200000  # 2024-01-01 00:00:00Z
    periods = 2880  # through 2024-01-02 23:59:00Z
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
            end_close=120.0,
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
            end_close=110.0,
        ),
    )

    api = AbyssAPI(data_root=tmp_path)
    result = api.export_ranked_day(
        date="2024-01-02",
        output_dir=tmp_path / "exports" / "day",
        symbols=["BTCUSDT", "ETHUSDT"],
        interval="1m",
        top_n=2,
    )

    assert result.exported_symbol_count == 2
    assert [file.output_path.name for file in result.exported_files] == [
        "001_BTCUSDT.parquet",
        "002_ETHUSDT.parquet",
    ]
    assert result.ranking_path.exists()
    assert result.manifest_path.exists()

    day_frame = pd.read_parquet(result.exported_files[0].output_path)
    assert len(day_frame) == 1440
    assert day_frame["symbol"].nunique() == 1
    assert day_frame["symbol"].iloc[0] == "BTCUSDT"
    assert day_frame["gainer_rank"].nunique() == 1
    assert int(day_frame["gainer_rank"].iloc[0]) == 1
    assert pd.Timestamp(day_frame["rank_timestamp"].iloc[0]).tz_convert("UTC") == pd.Timestamp("2024-01-02T23:59:00Z")

    ranking = pd.read_parquet(result.ranking_path)
    assert list(ranking["symbol"]) == ["BTCUSDT", "ETHUSDT"]
    assert list(ranking["gainer_rank"]) == [1, 2]


def test_api_exports_ranked_snapshot_csv_files(tmp_path: Path) -> None:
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
    result = api.export_ranked_snapshot(
        timestamp="2024-01-02T00:00:00Z",
        output_dir=tmp_path / "exports" / "snapshot",
        symbols=["BTCUSDT", "ETHUSDT"],
        interval="1m",
        output_format="csv",
        top_n=1,
    )

    assert result.exported_symbol_count == 1
    assert result.exported_files[0].output_path.name == "001_BTCUSDT.csv"
    assert result.ranking_path.name == "_ranking.csv"
    assert result.manifest_path.name == "_manifest.json"

    snapshot_frame = pd.read_csv(result.exported_files[0].output_path)
    assert len(snapshot_frame) == 1
    assert snapshot_frame.iloc[0]["symbol"] == "BTCUSDT"
    assert int(snapshot_frame.iloc[0]["gainer_rank"]) == 1


def test_api_export_ranked_day_overwrite_clears_output_dir(tmp_path: Path) -> None:
    start_ms = 1704067200000
    periods = 2880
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
            end_close=120.0,
        ),
    )

    output_dir = tmp_path / "exports" / "overwrite"
    output_dir.mkdir(parents=True, exist_ok=True)
    stale_file = output_dir / "stale.txt"
    stale_file.write_text("stale", encoding="utf-8")

    api = AbyssAPI(data_root=tmp_path)
    result = api.export_ranked_day(
        date="2024-01-02",
        output_dir=output_dir,
        symbols=["BTCUSDT"],
        interval="1m",
        overwrite=True,
    )

    assert result.exported_symbol_count == 1
    assert not stale_file.exists()
    assert (output_dir / "_manifest.json").exists()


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
    import pyarrow as pa
    import pyarrow.parquet as pq

    from qabyss.utils.paths import canonical_month_path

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
