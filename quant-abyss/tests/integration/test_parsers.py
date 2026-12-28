import csv
from decimal import Decimal

import pytest

from qabyss.exceptions import DataValidationError
from qabyss.schemas import get_schema


def test_parse_kline_rows() -> None:
    rows = csv.reader(
        [
            "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore",
            "1704067200000,42314.00,42335.80,42289.60,42331.90,289.641,1704067259999,12256155.25625,3310,175.211,7414459.86355,0",
        ]
    )
    parsed = get_schema("klines").parse_rows(rows)
    assert parsed[0]["open_time"] == 1704067200000
    assert parsed[0]["open"] == Decimal("42314.00")
    assert parsed[0]["count"] == 3310


def test_parse_headerless_kline_rows() -> None:
    rows = csv.reader(
        [
            "1704067200000,42314.00,42335.80,42289.60,42331.90,289.641,1704067259999,12256155.25625,3310,175.211,7414459.86355,0",
            "1704067260000,42331.90,42353.10,42331.80,42350.40,202.444,1704067319999,8572240.95470,1885,154.353,6535804.80720,0",
        ]
    )
    parsed = get_schema("klines").parse_rows(rows, expect_header=None)
    assert parsed[0]["open_time"] == 1704067200000
    assert parsed[1]["close"] == Decimal("42350.40")


def test_parse_agg_trade_rows() -> None:
    rows = csv.reader(
        [
            "agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker",
            "60988791,0.7793,24.0,131817831,131817831,1704067203140,false",
        ]
    )
    parsed = get_schema("aggTrades").parse_rows(rows)
    assert parsed[0]["agg_trade_id"] == 60988791
    assert parsed[0]["price"] == Decimal("0.7793")
    assert parsed[0]["is_buyer_maker"] is False


def test_invalid_header_raises() -> None:
    rows = csv.reader(
        [
            "open_time,open,wrong_header",
            "1704067200000,42314.00,42335.80",
        ]
    )
    with pytest.raises(DataValidationError):
        get_schema("klines").parse_rows(rows)
