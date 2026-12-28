"""End-to-end pipeline orchestrator for one observation day.

Steps:
  1. Load bars for [D-3, D+2) on a chosen universe
  2. Compute features
  3. Detect events whose peak falls on day D
  4. Enrich events with cross-sectional context
  5. Run signal-trigger / captured-return analysis per event
  6. Persist all artifacts to research/outputs/days/<date>/

Returns a PipelineResult bundle with all in-memory frames for downstream use.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI

from research.phase2.events import (
    EventDetectorConfig,
    detect_events,
    enrich_events,
    events_to_frame,
)
from research.phase2.features import FeatureConfig, compute_features
from research.phase2.loader import DayLoader, LoadResult
from research.phase2.signals import (
    DEFAULT_SIGNALS,
    SignalSpec,
    signal_aggregate,
    signal_analysis,
)


@dataclass
class PipelineResult:
    date: str
    output_dir: Path
    load: LoadResult
    features: pd.DataFrame
    events: pd.DataFrame             # enriched
    signal_analysis: pd.DataFrame
    signal_aggregate: pd.DataFrame


def run_day_pipeline(
    api: AbyssAPI,
    *,
    date: str,
    output_root: Path = Path("research/outputs/days"),
    rally_threshold: float = 0.20,
    interval: str = "5m",
    universe_name: str = "historical_download",
    signals: tuple[SignalSpec, ...] = DEFAULT_SIGNALS,
    save_features: bool = True,
) -> PipelineResult:
    out_dir = output_root / date
    out_dir.mkdir(parents=True, exist_ok=True)

    loader = DayLoader(api, interval=interval, universe_name=universe_name)
    load = loader.load(date)

    # Restrict feature/event work to symbols that actually traded on D
    traded = set(load.universe_traded)
    bars = load.bars[load.bars["symbol"].isin(traded)].copy()

    features = compute_features(bars, cfg=FeatureConfig(interval=interval))

    cfg = EventDetectorConfig(rally_threshold=rally_threshold)
    raw_events = detect_events(
        features,
        day_start=load.window.day_start,
        day_end=load.window.day_end,
        cfg=cfg,
    )
    events_df = events_to_frame(raw_events)
    enriched = enrich_events(events_df, features)

    analysis = signal_analysis(enriched, features, signals=signals)
    aggregate = signal_aggregate(analysis)

    # Persist
    load.coverage.to_parquet(out_dir / "coverage.parquet")
    if save_features:
        features.to_parquet(out_dir / "features.parquet")
    enriched.to_parquet(out_dir / "events.parquet")
    if not analysis.empty:
        analysis.to_parquet(out_dir / "signal_analysis.parquet")
        aggregate.to_csv(out_dir / "signal_aggregate.csv", index=False)

    return PipelineResult(
        date=date,
        output_dir=out_dir,
        load=load,
        features=features,
        events=enriched,
        signal_analysis=analysis,
        signal_aggregate=aggregate,
    )
