"""Candidate detection signals and per-event captured-return analysis.

For each rally event and each candidate signal, finds the FIRST bar in the
pre-rally window where the signal fires, then measures the trade you'd get
by entering at that bar's close and exiting at the rally peak high.

The output frame answers, for every (event, signal) pair:
  - fired           : did the signal cross threshold within the pre-rally window?
  - trigger_time    : first bar where it fired
  - trigger_close   : close at trigger (entry price)
  - lead_min        : minutes from trigger to peak
  - captured_pct    : peak_high / trigger_close - 1
  - mae_pct         : worst drawdown between trigger and peak, signed
  - bars_to_peak    : 5m bars from trigger to peak

Aggregates over many events show which signals deliver high captured return
with tolerable MAE and useful lead time.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SignalSpec:
    name: str
    feature: str
    threshold: float
    direction: str = "up"   # "up" = first bar where feature >= threshold; "down" = <=

    def fires(self, series: pd.Series) -> pd.Series:
        if self.direction == "up":
            return series >= self.threshold
        return series <= self.threshold


# Candidate signals — single-feature thresholded triggers.
# These are HYPOTHESES, not tuned parameters; thresholds are observational anchors.
DEFAULT_SIGNALS: tuple[SignalSpec, ...] = (
    # Volume-z signals (the expert's strongest finding)
    SignalSpec("vol_z72h_15", "volume_z_72h", 1.5),
    SignalSpec("vol_z72h_30", "volume_z_72h", 3.0),
    SignalSpec("vol_z72h_50", "volume_z_72h", 5.0),
    SignalSpec("vol_z6h_20", "volume_z_6h", 2.0),
    SignalSpec("vol_z6h_50", "volume_z_6h", 5.0),
    # Trade-count z signals (independent of size — measures participant breadth)
    SignalSpec("cnt_z72h_15", "count_z_72h", 1.5),
    SignalSpec("cnt_z72h_30", "count_z_72h", 3.0),
    # Quote-volume z (USD-weighted volume)
    SignalSpec("qvol_z72h_15", "quote_volume_z_72h", 1.5),
    SignalSpec("qvol_z72h_30", "quote_volume_z_72h", 3.0),
    # ATS z — discriminates whale vs retail dominance
    SignalSpec("ats_z72h_20", "ats_usd_z_72h", 2.0),
    # Buy-pressure raw thresholds
    SignalSpec("bp_55", "buy_pressure", 0.55),
    SignalSpec("bp_60", "buy_pressure", 0.60),
    SignalSpec("bp_70", "buy_pressure", 0.70),
    # Buy-pressure-excess z
    SignalSpec("bpx_z72h_15", "bp_excess_z_72h", 1.5),
    SignalSpec("bpx_z72h_30", "bp_excess_z_72h", 3.0),
    # Range expansion (volatility breakout)
    SignalSpec("range_z72h_20", "range_pct_z_72h", 2.0),
    SignalSpec("range_z72h_40", "range_pct_z_72h", 4.0),
    # Cross-sectional rank climb
    SignalSpec("rank_vel1h_10", "rank_velocity_1h", 10.0),
    SignalSpec("rank_vel1h_50", "rank_velocity_1h", 50.0),
    SignalSpec("rank_vel1h_200", "rank_velocity_1h", 200.0),
    SignalSpec("rank_vel15m_10", "rank_velocity_15m", 10.0),
    SignalSpec("rank_vel15m_50", "rank_velocity_15m", 50.0),
    # Momentum / state signals
    SignalSpec("consec_green_3", "consec_green", 3.0),
    SignalSpec("consec_green_5", "consec_green", 5.0),
    # Regime-change signals: surge AND trailing-quiet baseline.
    # These encode the APRUSDT pattern (quiet -> explosion at anchor) vs the
    # SIRENUSDT pattern (already-active -> further surge during dump).
    # Threshold 0.5 because the underlying feature is boolean (0/1).
    SignalSpec("rc_volz72_5_q1h", "rc_volz72_5_q1h", 0.5),
    SignalSpec("rc_volz72_5_q2h", "rc_volz72_5_q2h", 0.5),
    SignalSpec("rc_volz72_3_q1h", "rc_volz72_3_q1h", 0.5),
    SignalSpec("rc_volz72_3_q1h_strict", "rc_volz72_3_q1h_strict", 0.5),
    SignalSpec("rc_volz6_5_q1h", "rc_volz6_5_q1h", 0.5),
    SignalSpec("rc_volz6_3_q1h", "rc_volz6_3_q1h", 0.5),
    SignalSpec("rc_volz72_3_q1h_up", "rc_volz72_3_q1h_up", 0.5),
    SignalSpec("rc_volz72_5_q1h_up", "rc_volz72_5_q1h_up", 0.5),
    SignalSpec("rc_cntz72_3_q1h", "rc_cntz72_3_q1h", 0.5),
    SignalSpec("rc_rangez72_3_q1h", "rc_rangez72_3_q1h", 0.5),
    SignalSpec("rc_bp_70_q1h", "rc_bp_70_q1h", 0.5),
    # Quality signals (ER, body_dom — clean directional move underway).
    # These are CONFIRMATION signals, not leading. They fire when bars are already stacking up.
    SignalSpec("er12_05", "er_12b", 0.5),
    SignalSpec("er12_07", "er_12b", 0.7),
    SignalSpec("er24_05", "er_24b", 0.5),
    SignalSpec("bd12_05", "body_dom_12b", 0.5),
    SignalSpec("bd12_07", "body_dom_12b", 0.7),
    SignalSpec("bd24_05", "body_dom_24b", 0.5),
    SignalSpec("bull12_07", "bull_share_12b", 0.7),
    SignalSpec("zdisp12_20", "z_displacement_12b", 2.0),
    SignalSpec("zdisp12_30", "z_displacement_12b", 3.0),
    SignalSpec("regr2_12_06", "reg_r2_12b", 0.6),
    SignalSpec("regr2_12_08", "reg_r2_12b", 0.8),
    SignalSpec("regslope_atr12_03", "reg_slope_atr_12b", 0.3),
    # Compression breakout
    SignalSpec("breakout_compression", "breakout_above_compression", 0.5),
    # Composite signals — regime-change AND quality confirmation
    SignalSpec("rc_volz72_3_q1h_AND_quality", "rc_volz72_3_q1h_AND_quality", 0.5),
    SignalSpec("rc_volz72_5_q1h_AND_quality", "rc_volz72_5_q1h_AND_quality", 0.5),
    SignalSpec("rc_bp_70_q1h_AND_quality", "rc_bp_70_q1h_AND_quality", 0.5),
)


def find_first_trigger(
    feat: pd.DataFrame,
    signal: SignalSpec,
    *,
    search_start: pd.Timestamp,
    search_end: pd.Timestamp,
) -> dict | None:
    """Return the first bar in [search_start, search_end) where the signal fires."""
    if signal.feature not in feat.columns:
        return None
    mask = (feat["open_time"] >= search_start) & (feat["open_time"] < search_end)
    window = feat[mask]
    if window.empty:
        return None
    series = window[signal.feature]
    fire_mask = signal.fires(series).fillna(False)
    if not fire_mask.any():
        return None
    first_idx = fire_mask.idxmax()  # first True
    row = window.loc[first_idx]
    return {
        "trigger_time": row["open_time"],
        "trigger_close": float(row["close"]),
        "trigger_low": float(row["low"]),
        "trigger_high": float(row["high"]),
        "feature_value_at_trigger": float(series.loc[first_idx]),
    }


def analyze_event_signal(
    event_row: pd.Series,
    symbol_features: pd.DataFrame,
    signal: SignalSpec,
    *,
    pre_window_hours: float = 24.0,
) -> dict:
    """Find first trigger and compute capture metrics for one (event, signal)."""
    anchor_time = event_row["anchor_time"]
    peak_time = event_row["peak_time"]
    peak_high = float(event_row["peak_high"])
    search_start = anchor_time - timedelta(hours=pre_window_hours)
    search_end = peak_time

    base = {
        "symbol": event_row["symbol"],
        "anchor_time": anchor_time,
        "peak_time": peak_time,
        "peak_return_pct": float(event_row["peak_return_pct"]),
        "label_cleanliness": event_row.get("label_cleanliness", ""),
        "label_shape": event_row.get("label_shape", ""),
        "label_novelty": event_row.get("label_novelty", ""),
        "signal": signal.name,
        "signal_feature": signal.feature,
        "signal_threshold": signal.threshold,
    }

    trigger = find_first_trigger(
        symbol_features, signal, search_start=search_start, search_end=search_end
    )
    if trigger is None:
        return {
            **base,
            "fired": False,
            "trigger_time": pd.NaT,
            "trigger_close": np.nan,
            "feature_value_at_trigger": np.nan,
            "lead_min": np.nan,
            "captured_pct": np.nan,
            "mae_pct": np.nan,
            "bars_to_peak": np.nan,
            "trigger_before_anchor": np.nan,
        }

    lead_min = (peak_time - trigger["trigger_time"]).total_seconds() / 60.0
    captured = peak_high / trigger["trigger_close"] - 1.0

    # Max adverse excursion (MAE) between trigger and peak: lowest low / trigger_close - 1
    between_mask = (
        (symbol_features["open_time"] >= trigger["trigger_time"])
        & (symbol_features["open_time"] <= peak_time)
    )
    between = symbol_features[between_mask]
    if between.empty:
        mae = 0.0
        bars_to_peak = 0
    else:
        mae = between["low"].min() / trigger["trigger_close"] - 1.0
        bars_to_peak = int(between_mask.sum() - 1)

    return {
        **base,
        "fired": True,
        "trigger_time": trigger["trigger_time"],
        "trigger_close": trigger["trigger_close"],
        "feature_value_at_trigger": trigger["feature_value_at_trigger"],
        "lead_min": lead_min,
        "captured_pct": float(captured),
        "mae_pct": float(mae),
        "bars_to_peak": bars_to_peak,
        "trigger_before_anchor": bool(trigger["trigger_time"] < anchor_time),
    }


def signal_analysis(
    events_df: pd.DataFrame,
    features: pd.DataFrame,
    *,
    signals: Iterable[SignalSpec] = DEFAULT_SIGNALS,
    pre_window_hours: float = 24.0,
) -> pd.DataFrame:
    """Run signal-trigger analysis across all events × signals. Returns long-form frame."""
    if events_df.empty:
        return pd.DataFrame()

    features_by_symbol = dict(tuple(features.groupby("symbol", sort=False)))
    signals = list(signals)

    rows: list[dict] = []
    for _, ev in events_df.iterrows():
        sym_feat = features_by_symbol.get(ev["symbol"])
        if sym_feat is None or sym_feat.empty:
            continue
        for sig in signals:
            rows.append(
                analyze_event_signal(ev, sym_feat, sig, pre_window_hours=pre_window_hours)
            )
    return pd.DataFrame(rows)


def add_trailing_stop_realizations(
    analysis: pd.DataFrame,
    features: pd.DataFrame,
    *,
    stop_pcts: tuple[float, ...] = (0.05, 0.10, 0.15),
    max_hold_bars: int = 288,
) -> pd.DataFrame:
    """For each fired (event, signal) trigger, simulate a trailing-stop exit.

    A trailing stop tracks running_max(high) from entry. Exit when low <= running_max * (1 - stop_pct).
    Adds columns:
      - trail_{X}_captured_pct  : realized return at exit (negative if stopped quickly)
      - trail_{X}_exit_bars     : bars from entry to exit
      - trail_{X}_stopped       : True if stop was hit (False = exited at max_hold)

    Vectorized via numpy.maximum.accumulate inside a per-row loop. Operates on
    columns that already exist in the analysis frame produced by signal_analysis(...).
    """
    out = analysis.copy()
    if out.empty:
        return out

    features_by_symbol = dict(tuple(features.groupby("symbol", sort=False)))

    cols: dict[str, list] = {}
    for s in stop_pcts:
        label = f"trail_{int(round(s * 100)):02d}"
        cols[f"{label}_captured_pct"] = []
        cols[f"{label}_exit_bars"] = []
        cols[f"{label}_stopped"] = []

    for _, row in out.iterrows():
        if not row.get("fired", False) or pd.isna(row.get("trigger_close")):
            for s in stop_pcts:
                label = f"trail_{int(round(s * 100)):02d}"
                cols[f"{label}_captured_pct"].append(np.nan)
                cols[f"{label}_exit_bars"].append(np.nan)
                cols[f"{label}_stopped"].append(False)
            continue
        sf = features_by_symbol.get(row["symbol"])
        if sf is None or sf.empty:
            for s in stop_pcts:
                label = f"trail_{int(round(s * 100)):02d}"
                cols[f"{label}_captured_pct"].append(np.nan)
                cols[f"{label}_exit_bars"].append(np.nan)
                cols[f"{label}_stopped"].append(False)
            continue
        after = sf[sf["open_time"] > row["trigger_time"]].sort_values("open_time").head(max_hold_bars)
        if after.empty:
            for s in stop_pcts:
                label = f"trail_{int(round(s * 100)):02d}"
                cols[f"{label}_captured_pct"].append(0.0)
                cols[f"{label}_exit_bars"].append(0)
                cols[f"{label}_stopped"].append(False)
            continue
        highs = after["high"].to_numpy()
        lows = after["low"].to_numpy()
        closes = after["close"].to_numpy()
        entry = float(row["trigger_close"])
        running_high = np.maximum.accumulate(np.maximum(highs, entry))
        for s in stop_pcts:
            label = f"trail_{int(round(s * 100)):02d}"
            stop_prices = running_high * (1.0 - s)
            stop_hit = lows <= stop_prices
            if stop_hit.any():
                idx = int(stop_hit.argmax())
                # Use the stop price as exit (idealized, no slippage)
                exit_price = float(stop_prices[idx])
                cols[f"{label}_captured_pct"].append(exit_price / entry - 1.0)
                cols[f"{label}_exit_bars"].append(idx + 1)
                cols[f"{label}_stopped"].append(True)
            else:
                exit_price = float(closes[-1])
                cols[f"{label}_captured_pct"].append(exit_price / entry - 1.0)
                cols[f"{label}_exit_bars"].append(len(after))
                cols[f"{label}_stopped"].append(False)

    for k, v in cols.items():
        out[k] = v
    return out


def trailing_stop_aggregate(
    analysis_with_trails: pd.DataFrame,
    *,
    stop_pcts: tuple[float, ...] = (0.05, 0.10, 0.15),
) -> pd.DataFrame:
    """Aggregate trailing-stop realized returns per signal."""
    if analysis_with_trails.empty:
        return pd.DataFrame()
    fired = analysis_with_trails[analysis_with_trails["fired"]]
    if fired.empty:
        return pd.DataFrame()
    rows = []
    for sig, grp in fired.groupby(["signal", "signal_feature", "signal_threshold"], sort=False):
        row = {
            "signal": sig[0],
            "signal_feature": sig[1],
            "signal_threshold": sig[2],
            "n_fired": int(len(grp)),
        }
        for s in stop_pcts:
            label = f"trail_{int(round(s * 100)):02d}"
            col = f"{label}_captured_pct"
            sub = grp[col].dropna()
            row[f"{label}_median"] = float(sub.median()) if not sub.empty else float("nan")
            row[f"{label}_p25"] = float(sub.quantile(0.25)) if not sub.empty else float("nan")
            row[f"{label}_p75"] = float(sub.quantile(0.75)) if not sub.empty else float("nan")
            row[f"{label}_win_rate"] = float((sub > 0).mean()) if not sub.empty else float("nan")
            row[f"{label}_stop_rate"] = float(grp[f"{label}_stopped"].mean())
        rows.append(row)
    return pd.DataFrame(rows).sort_values("trail_10_median", ascending=False)


def signal_aggregate(analysis: pd.DataFrame) -> pd.DataFrame:
    """Per-signal aggregate stats across events. Useful for ranking signals."""
    if analysis.empty:
        return pd.DataFrame()

    fired = analysis[analysis["fired"]]
    grouped = fired.groupby(["signal", "signal_feature", "signal_threshold"], sort=False)
    total_events_by_signal = analysis.groupby("signal")["fired"].count()

    agg = grouped.agg(
        n_fired=("fired", "sum"),
        median_lead_min=("lead_min", "median"),
        p25_lead_min=("lead_min", lambda s: s.quantile(0.25)),
        p75_lead_min=("lead_min", lambda s: s.quantile(0.75)),
        median_captured_pct=("captured_pct", "median"),
        p25_captured_pct=("captured_pct", lambda s: s.quantile(0.25)),
        p75_captured_pct=("captured_pct", lambda s: s.quantile(0.75)),
        median_mae_pct=("mae_pct", "median"),
        p25_mae_pct=("mae_pct", lambda s: s.quantile(0.25)),
        n_before_anchor=("trigger_before_anchor", "sum"),
    )
    agg["fire_rate"] = agg["n_fired"] / total_events_by_signal.reindex(agg.index.get_level_values(0)).values
    agg["before_anchor_rate"] = agg["n_before_anchor"] / agg["n_fired"]
    agg = agg.reset_index().sort_values("median_captured_pct", ascending=False)
    return agg
