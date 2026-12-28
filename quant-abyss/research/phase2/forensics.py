"""Per-event forensic analysis.

For one rally event, produces:
  - Header summary (symbol, times, labels, key metrics)
  - Pre-window stats (median features in [anchor-3h, anchor-30min])
  - Anchor-zoom bar table (anchor +/- N bars at 5m resolution)
  - Signal trigger table (which signals fired when, relative to anchor and peak)
  - Optional peak-zoom bar table

Designed for terminal-readable output. Saves a .txt to disk for later review.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd

from research.phase2.signals import DEFAULT_SIGNALS, SignalSpec


# Columns surfaced in the bar-zoom table, in column order
ZOOM_COLUMNS: tuple[str, ...] = (
    "open_time",
    "close",
    "ret_1b",
    "volume_z_6h",
    "volume_z_72h",
    "count_z_72h",
    "ats_usd_z_72h",
    "buy_pressure",
    "bp_excess_z_72h",
    "range_pct_z_72h",
    "gainer_rank",
    "rank_velocity_15m",
    "consec_green",
    "close_position",
    "log_return",
)

ZOOM_HEADERS: dict[str, str] = {
    "open_time":           "time(HH:MM)",
    "close":               "close",
    "ret_1b":              "r1b%",
    "volume_z_6h":         "v_z6h",
    "volume_z_72h":        "v_z72",
    "count_z_72h":         "c_z72",
    "ats_usd_z_72h":       "a_z72",
    "buy_pressure":        "bp",
    "bp_excess_z_72h":     "bpx_z",
    "range_pct_z_72h":     "rng_z",
    "gainer_rank":         "rank",
    "rank_velocity_15m":   "rv15",
    "consec_green":        "cg",
    "close_position":      "cp",
    "log_return":          "lret",
}


def _fmt_cell(value, col: str) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "-"
    if col == "open_time":
        return value.strftime("%H:%M")
    if col == "close":
        # Adaptive precision for prices
        if abs(value) >= 100:
            return f"{value:.2f}"
        if abs(value) >= 1:
            return f"{value:.4f}"
        return f"{value:.6f}"
    if col in ("ret_1b", "log_return"):
        return f"{value*100:+.1f}"
    if col in ("volume_z_6h", "volume_z_72h", "count_z_72h", "ats_usd_z_72h",
               "bp_excess_z_72h", "range_pct_z_72h"):
        return f"{value:+.2f}"
    if col == "buy_pressure":
        return f"{value:.2f}"
    if col == "gainer_rank":
        return f"{int(value):d}"
    if col == "rank_velocity_15m":
        return f"{int(value):+d}"
    if col == "consec_green":
        return f"{int(value):d}"
    if col == "close_position":
        return f"{value:.2f}"
    return str(value)


def _build_zoom_table(rows: pd.DataFrame, anchor_rel_col_name: str) -> str:
    if rows.empty:
        return "(empty)"
    out = StringIO()
    # Header
    widths: dict[str, int] = {}
    headers = [anchor_rel_col_name] + [ZOOM_HEADERS[c] for c in ZOOM_COLUMNS]
    for h in headers:
        widths[h] = max(len(h), 5)
    # Pre-compute formatted cells
    formatted: list[list[str]] = []
    rel_values = rows[anchor_rel_col_name].tolist()
    for i, (_, row) in enumerate(rows.iterrows()):
        cells = [f"{rel_values[i]:+d}"]
        for col in ZOOM_COLUMNS:
            cells.append(_fmt_cell(row.get(col), col))
        formatted.append(cells)
        for h, cell in zip(headers, cells):
            widths[h] = max(widths[h], len(cell))
    # Render header
    header_line = "  ".join(h.rjust(widths[h]) for h in headers)
    out.write(header_line + "\n")
    out.write("-" * len(header_line) + "\n")
    for cells in formatted:
        line = "  ".join(c.rjust(widths[headers[j]]) for j, c in enumerate(cells))
        out.write(line + "\n")
    return out.getvalue()


def _pre_window_stats(sf: pd.DataFrame, anchor_idx: int, *, lo: int = 36, hi: int = 6) -> dict:
    """Summary stats over the [anchor - lo*5min, anchor - hi*5min] window."""
    a = max(0, anchor_idx - lo)
    b = max(0, anchor_idx - hi)
    if b <= a:
        return {}
    win = sf.iloc[a:b]
    cols = (
        "volume_z_72h", "volume_z_6h", "count_z_72h", "ats_usd_z_72h",
        "buy_pressure", "bp_excess_z_72h", "range_pct_z_72h",
        "rank_velocity_15m", "rank_velocity_1h",
    )
    stats = {}
    for c in cols:
        if c not in win.columns:
            continue
        s = win[c].dropna()
        if s.empty:
            stats[c] = {"median": np.nan, "max": np.nan, "min": np.nan, "last": np.nan}
            continue
        stats[c] = {
            "median": float(s.median()),
            "max": float(s.max()),
            "min": float(s.min()),
            "last": float(win[c].iloc[-1]) if not pd.isna(win[c].iloc[-1]) else np.nan,
        }
    return stats


def _signal_triggers_for_event(
    event_row: pd.Series,
    sf: pd.DataFrame,
    *,
    signals: tuple[SignalSpec, ...] = DEFAULT_SIGNALS,
    pre_window_hours: float = 24.0,
) -> pd.DataFrame:
    anchor_time = event_row["anchor_time"]
    peak_time = event_row["peak_time"]
    search_start = anchor_time - timedelta(hours=pre_window_hours)
    rows = []
    for sig in signals:
        if sig.feature not in sf.columns:
            rows.append({"signal": sig.name, "fired": False})
            continue
        mask = (sf["open_time"] >= search_start) & (sf["open_time"] < peak_time)
        win = sf[mask]
        if win.empty:
            rows.append({"signal": sig.name, "fired": False})
            continue
        fire_mask = sig.fires(win[sig.feature]).fillna(False)
        if not fire_mask.any():
            rows.append({"signal": sig.name, "fired": False})
            continue
        first_idx = fire_mask.idxmax()
        first_time = win.loc[first_idx, "open_time"]
        first_close = win.loc[first_idx, "close"]
        captured = event_row["peak_high"] / first_close - 1.0
        # MAE
        between = sf[(sf["open_time"] >= first_time) & (sf["open_time"] <= peak_time)]
        mae = between["low"].min() / first_close - 1.0 if not between.empty else 0.0
        rows.append({
            "signal": sig.name,
            "threshold": sig.threshold,
            "fired": True,
            "trigger_time": first_time,
            "lead_to_anchor_min": int((anchor_time - first_time).total_seconds() / 60),
            "lead_to_peak_min": int((peak_time - first_time).total_seconds() / 60),
            "captured_pct": captured,
            "mae_pct": mae,
            "feature_value": float(win.loc[first_idx, sig.feature]),
        })
    return pd.DataFrame(rows)


def forensic_report(
    event_row: pd.Series,
    features: pd.DataFrame,
    *,
    anchor_zoom_bars: int = 24,
    peak_zoom_bars: int = 12,
    pre_window_lo_bars: int = 36,
    pre_window_hi_bars: int = 6,
) -> str:
    """Produce a multi-section text report for one event."""
    sym = event_row["symbol"]
    sf = features[features["symbol"] == sym].sort_values("open_time").reset_index(drop=True)
    if sf.empty:
        return f"=== {sym} : no feature data ===\n"

    anchor_time = event_row["anchor_time"]
    peak_time = event_row["peak_time"]
    anchor_match = sf.index[sf["open_time"] == anchor_time]
    peak_match = sf.index[sf["open_time"] == peak_time]
    if len(anchor_match) == 0 or len(peak_match) == 0:
        return f"=== {sym} : anchor/peak not found in features ===\n"
    anchor_idx = int(anchor_match[0])
    peak_idx = int(peak_match[0])

    buf = StringIO()
    # --- Header ---
    buf.write("=" * 100 + "\n")
    buf.write(f"  {sym}\n")
    buf.write("=" * 100 + "\n")
    buf.write(f"  anchor : {anchor_time}    bar_idx={anchor_idx}\n")
    buf.write(f"  peak   : {peak_time}    bar_idx={peak_idx}\n")
    buf.write(f"  peak_return        : {event_row['peak_return_pct']*100:+.1f}%\n")
    buf.write(f"  time_to_peak_min   : {event_row['time_to_peak_min']}\n")
    buf.write(f"  max_1h_burst       : {event_row.get('max_1h_burst_pct', np.nan)*100:+.1f}%\n")
    buf.write(f"  retrace_6h         : {event_row['retrace_6h_pct']*100:.0f}%\n")
    buf.write(f"  retrace_24h        : {event_row['retrace_24h_pct']*100:.0f}%\n")
    buf.write(f"  cleanliness        : {event_row['label_cleanliness']}\n")
    buf.write(f"  shape              : {event_row['label_shape']}\n")
    buf.write(f"  novelty (heuristic): {event_row['label_novelty']}\n")
    if "liquidity_decile_at_anchor" in event_row.index:
        buf.write(f"  liquidity_decile   : {event_row['liquidity_decile_at_anchor']}\n")
    if "quote_volume_24h_at_anchor" in event_row.index:
        qv = event_row["quote_volume_24h_at_anchor"]
        if pd.notna(qv):
            buf.write(f"  qvol_24h_at_anchor : ${qv/1e6:.1f}M\n")
    if "gainer_rank_at_anchor" in event_row.index:
        ra = event_row["gainer_rank_at_anchor"]
        rp = event_row.get("gainer_rank_at_peak", np.nan)
        buf.write(f"  rank: anchor={int(ra) if pd.notna(ra) else '-'} -> peak={int(rp) if pd.notna(rp) else '-'}\n")

    # --- Pre-window stats ---
    pre = _pre_window_stats(sf, anchor_idx, lo=pre_window_lo_bars, hi=pre_window_hi_bars)
    buf.write("\n")
    buf.write(f"-- pre-window stats: [anchor-{pre_window_lo_bars*5}min, anchor-{pre_window_hi_bars*5}min] --\n")
    if not pre:
        buf.write("  (insufficient pre-anchor data)\n")
    else:
        buf.write(f"  {'feature':<22}  {'median':>8}  {'max':>8}  {'min':>8}  {'last':>8}\n")
        for col, vals in pre.items():
            buf.write(f"  {col:<22}  {vals['median']:>+8.2f}  {vals['max']:>+8.2f}  {vals['min']:>+8.2f}  {vals['last']:>+8.2f}\n")

    # --- Anchor zoom ---
    a_lo = max(0, anchor_idx - anchor_zoom_bars)
    a_hi = min(len(sf), anchor_idx + anchor_zoom_bars + 1)
    zoom = sf.iloc[a_lo:a_hi].copy()
    zoom["b"] = list(range(a_lo - anchor_idx, a_hi - anchor_idx))
    buf.write("\n")
    buf.write(f"-- anchor zoom: bars [{a_lo - anchor_idx:+d}, {a_hi - anchor_idx - 1:+d}] around anchor --\n")
    buf.write(_build_zoom_table(zoom, "b"))

    # --- Peak zoom (compact) ---
    p_lo = max(0, peak_idx - peak_zoom_bars)
    p_hi = min(len(sf), peak_idx + (peak_zoom_bars // 2) + 1)
    pz = sf.iloc[p_lo:p_hi].copy()
    pz["b"] = list(range(p_lo - peak_idx, p_hi - peak_idx))
    buf.write("\n")
    buf.write(f"-- peak zoom: bars [{p_lo - peak_idx:+d}, {p_hi - peak_idx - 1:+d}] around peak --\n")
    buf.write(_build_zoom_table(pz, "b"))

    # --- Signal triggers ---
    trig = _signal_triggers_for_event(event_row, sf)
    fired = trig[trig["fired"]].sort_values("lead_to_peak_min", ascending=False)
    not_fired = trig[~trig["fired"]]
    buf.write("\n")
    buf.write(f"-- signal triggers (pre-rally window = anchor - 6h up to peak) --\n")
    if fired.empty:
        buf.write("  (no signals fired)\n")
    else:
        buf.write(f"  {'signal':<18}  {'thr':>6}  {'fire_time':<19}  {'lead2anchor':>11}  {'lead2peak':>9}  {'captured%':>9}  {'mae%':>6}\n")
        for _, r in fired.iterrows():
            ft = r["trigger_time"].strftime("%Y-%m-%d %H:%M")
            buf.write(
                f"  {r['signal']:<18}  {r['threshold']:>6.2f}  {ft:<19}  "
                f"{int(r['lead_to_anchor_min']):>+11d}  {int(r['lead_to_peak_min']):>9d}  "
                f"{r['captured_pct']*100:>+9.1f}  {r['mae_pct']*100:>+6.1f}\n"
            )
    if not not_fired.empty:
        buf.write(f"  (did not fire: {', '.join(not_fired['signal'].tolist())})\n")

    buf.write("\n")
    return buf.getvalue()


def write_forensic_reports(
    events_df: pd.DataFrame,
    features: pd.DataFrame,
    output_dir: Path,
    *,
    symbols: list[str] | None = None,
    max_events: int | None = None,
) -> list[Path]:
    """Write one .txt forensic per selected event. Returns list of paths written."""
    output_dir.mkdir(parents=True, exist_ok=True)
    if symbols is not None:
        wanted = set(s.upper() for s in symbols)
        sel = events_df[events_df["symbol"].isin(wanted)]
    else:
        sel = events_df
    if max_events is not None:
        sel = sel.head(max_events)
    written: list[Path] = []
    for _, ev in sel.iterrows():
        report = forensic_report(ev, features)
        stamp = ev["anchor_time"].strftime("%Y%m%dT%H%M")
        path = output_dir / f"{ev['symbol']}_anchor_{stamp}.txt"
        path.write_text(report, encoding="utf-8")
        written.append(path)
    return written
