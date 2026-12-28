from qabyss.catalog.universe import list_symbol_folders


def test_list_symbols_ignores_system_directories(tmp_path) -> None:
    (tmp_path / "binance" / "usdm_futures" / "BTCUSDT").mkdir(parents=True)
    (tmp_path / "binance" / "usdm_futures" / "_manifest").mkdir(parents=True)
    (tmp_path / "binance" / "usdm_futures" / "_exchange_info").mkdir(parents=True)

    assert list_symbol_folders(root=tmp_path) == ["BTCUSDT"]
