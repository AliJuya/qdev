from qsyntheke import (
    API_VERSION,
    PACKAGE_NAME,
    ArtifactFormat,
    ArtifactRef,
    Bar,
    DataRequest,
    EventEnvelope,
    EventSource,
    EventType,
    ExchangeName,
    MarketType,
    OrderIntent,
    OrderType,
    PositionSide,
    RunManifest,
    RunStatus,
    Side,
    TimeRange,
)


def test_import_surface() -> None:
    assert API_VERSION == "0.1.0"
    assert PACKAGE_NAME == "quant-syntheke"


def test_bar_contract_instantiation() -> None:
    bar = Bar(
        symbol="ethusdt",
        exchange=ExchangeName.BINANCE,
        market=MarketType.USDM_FUTURES,
        timeframe="5m",
        open_time="2026-01-01T00:00:00Z",
        close_time="2026-01-01T00:05:00Z",
        open=100.0,
        high=103.0,
        low=99.0,
        close=102.0,
        volume=10.0,
    )
    assert bar.symbol == "ETHUSDT"


def test_order_intent_requires_sizing() -> None:
    intent = OrderIntent(
        order_intent_id="oid-1",
        strategy_id="trend-1",
        source="strategy",
        event_time="2026-01-01T00:05:00Z",
        symbol="ETHUSDT",
        side=Side.BUY,
        position_side=PositionSide.LONG,
        order_type=OrderType.MARKET,
        quantity=1.0,
    )
    assert intent.quantity == 1.0


def test_run_manifest_can_reference_artifacts() -> None:
    artifact = ArtifactRef(
        artifact_id="artifact-1",
        logical_name="summary",
        path="artifacts/runs/run-1/summary.json",
        format=ArtifactFormat.JSON,
    )
    manifest = RunManifest(
        run_id="run-1",
        system_name="quant-research",
        run_type="experiment",
        status=RunStatus.INITIALIZED,
        started_at="2026-01-01T00:00:00Z",
        output_artifacts=(artifact,),
    )
    request = DataRequest(
        request_id="request-1",
        dataset_name="klines",
        exchange=ExchangeName.BINANCE,
        market=MarketType.USDM_FUTURES,
        symbols=("BTCUSDT",),
        time_range=TimeRange(start="2026-01-01T00:00:00Z", end="2026-01-02T00:00:00Z"),
        timeframe="5m",
    )
    assert manifest.output_artifacts[0].logical_name == "summary"
    assert request.symbols == ("BTCUSDT",)


def test_event_envelope_contract_instantiation() -> None:
    event = EventEnvelope(
        event_id="evt-1",
        event_type=EventType.FILL_RECEIVED,
        source=EventSource.BACKTEST,
        event_time="2026-01-01T00:05:00Z",
        sequence=3,
        subject="ETHUSDT",
        payload={"fill_notional_usd": 10.5},
        metadata={"run_id": "run-1"},
    )
    assert event.event_type == EventType.FILL_RECEIVED
    assert event.metadata["run_id"] == "run-1"

