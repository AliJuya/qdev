from pathlib import Path

import pyarrow.parquet as pq

from qabyss.catalog.symbol_status import load_symbol_metadata
from qabyss.ingest.downloader import MonthlyDownloadRequest
from qabyss.ingest.writer import MonthlyParquetWriter


def test_monthly_parquet_writer_writes_compressed_klines_month(tmp_path: Path) -> None:
    csv_path = tmp_path / "BTCUSDT-1m-2024-01.csv"
    csv_path.write_text(
        "\n".join(
            [
                "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore",
                "1704067200000,42314.00,42335.80,42289.60,42331.90,289.641,1704067259999,12256155.25625,3310,175.211,7414459.86355,0",
                "1704067260000,42331.90,42353.10,42331.80,42350.40,202.444,1704067319999,8572240.95470,1885,154.353,6535804.80720,0",
            ]
        ),
        encoding="utf-8",
    )
    request = MonthlyDownloadRequest(
        symbol="BTCUSDT",
        dataset="klines",
        year=2024,
        month=1,
        interval="1m",
    )
    writer = MonthlyParquetWriter(data_root=tmp_path)
    result = writer.write_month_from_csv(request, csv_path)

    assert result.parquet_path.exists()
    assert result.row_count == 2
    assert result.reused_existing_file is False

    metadata = pq.read_metadata(result.parquet_path)
    assert metadata.num_rows == 2
    assert metadata.row_group(0).column(0).compression == "ZSTD"
    schema_meta = metadata.schema.to_arrow_schema().metadata or {}
    assert schema_meta[b"qabyss.schema_version"] == b"klines.v2.scaled_int"
    assert schema_meta[b"qabyss.scale.open"] == b"2"
    assert schema_meta[b"qabyss.scale.volume"] == b"3"
    assert schema_meta[b"qabyss.scale.quote_volume"] == b"5"

    table = pq.read_table(result.parquet_path)
    assert str(table.schema.field("open").type) == "int64"
    assert table.column("open")[0].as_py() == 4231400
    assert table.column("quote_volume")[0].as_py() == 1225615525625
    assert table.column("count")[0].as_py() == 3310
    metadata = load_symbol_metadata("BTCUSDT", root=tmp_path)
    interval_state = metadata["local_datasets"]["klines"]["intervals"]["1m"]
    assert interval_state["latest_parquet_month"] == "2024-01"
    assert interval_state["latest_kline_open_time"] == 1704067260000
    assert interval_state["latest_kline_close_time"] == 1704067319999
    assert metadata["data_coverage"]["has_local_data"] is True
    assert metadata["data_coverage"]["latest_parquet_month"] == "2024-01"
    assert metadata["data_coverage"]["latest_data_timestamp"] == 1704067319999
    assert metadata["data_coverage"]["latest_data_timestamp_field"] == "kline_close_time"
    assert metadata["data_coverage"]["latest_data_dataset"] == "klines"
    assert metadata["data_coverage"]["latest_data_interval"] == "1m"


def test_monthly_parquet_writer_reuses_existing_file(tmp_path: Path) -> None:
    csv_path = tmp_path / "BTCUSDT-1m-2024-01.csv"
    csv_path.write_text(
        "\n".join(
            [
                "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore",
                "1704067200000,42314.00,42335.80,42289.60,42331.90,289.641,1704067259999,12256155.25625,3310,175.211,7414459.86355,0",
            ]
        ),
        encoding="utf-8",
    )
    request = MonthlyDownloadRequest(
        symbol="BTCUSDT",
        dataset="klines",
        year=2024,
        month=1,
        interval="1m",
    )
    writer = MonthlyParquetWriter(data_root=tmp_path)
    first = writer.write_month_from_csv(request, csv_path)
    second = writer.write_month_from_csv(request, csv_path)

    assert first.reused_existing_file is False
    assert second.reused_existing_file is True
    assert second.row_count == 1


def test_monthly_parquet_writer_writes_compressed_agg_trades_month(tmp_path: Path) -> None:
    csv_path = tmp_path / "ETHUSDT-aggTrades-2024-01.csv"
    csv_path.write_text(
        "\n".join(
            [
                "agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker",
                "60988791,0.7793,24.0,131817831,131817831,1704067203140,false",
                "60988792,0.7801,12.5,131817832,131817833,1704067204140,true",
            ]
        ),
        encoding="utf-8",
    )
    request = MonthlyDownloadRequest(
        symbol="ETHUSDT",
        dataset="agg_trades",
        year=2024,
        month=1,
        interval=None,
    )
    writer = MonthlyParquetWriter(data_root=tmp_path)
    result = writer.write_month_from_csv(request, csv_path)

    assert result.parquet_path.exists()
    assert result.row_count == 2
    assert result.reused_existing_file is False

    metadata = pq.read_metadata(result.parquet_path)
    assert metadata.num_rows == 2
    assert metadata.row_group(0).column(0).compression == "ZSTD"
    schema_meta = metadata.schema.to_arrow_schema().metadata or {}
    assert schema_meta[b"qabyss.schema_version"] == b"agg_trades.v1.scaled_int"
    assert schema_meta[b"qabyss.scale.price"] == b"4"
    assert schema_meta[b"qabyss.scale.quantity"] == b"1"
    assert schema_meta[b"qabyss.time_column"] == b"transact_time"
    assert schema_meta[b"qabyss.time_max"] == b"1704067204140"

    table = pq.read_table(result.parquet_path)
    assert str(table.schema.field("price").type) == "int64"
    assert table.column("price")[0].as_py() == 7793
    assert table.column("quantity")[1].as_py() == 125
    assert table.column("is_buyer_maker")[1].as_py() is True

    metadata = load_symbol_metadata("ETHUSDT", root=tmp_path)
    dataset_state = metadata["local_datasets"]["aggTrades"]
    assert dataset_state["latest_parquet_month"] == "2024-01"
    assert dataset_state["latest_time_column"] == "transact_time"
    assert dataset_state["latest_time_max"] == 1704067204140
    assert metadata["data_coverage"]["latest_data_timestamp"] == 1704067204140
    assert metadata["data_coverage"]["latest_data_dataset"] == "aggTrades"
    assert metadata["data_coverage"]["latest_data_interval"] is None


def test_monthly_parquet_writer_accepts_agg_trades_alias_name(tmp_path: Path) -> None:
    csv_path = tmp_path / "ETHUSDT-aggTrades-2024-01.csv"
    csv_path.write_text(
        "\n".join(
            [
                "agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker",
                "60988791,0.7793,24.0,131817831,131817831,1704067203140,false",
            ]
        ),
        encoding="utf-8",
    )
    request = MonthlyDownloadRequest(
        symbol="ETHUSDT",
        dataset="aggTrades",
        year=2024,
        month=1,
        interval=None,
    )
    writer = MonthlyParquetWriter(data_root=tmp_path)
    result = writer.write_month_from_csv(request, csv_path)

    assert result.parquet_path.exists()
    metadata = pq.read_metadata(result.parquet_path)
    assert metadata.num_rows == 1
