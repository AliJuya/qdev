"""Day characterization.

Lightweight scan of a date range that surfaces, per UTC day:
  - top mover by max forward-24h price change
  - count of symbols hitting >= R% (multiple thresholds)
  - breadth (fraction of universe up / down)
  - BTC / ETH return on the day for context

Uses api.gainer_history to compute rolling 24h change for the universe and then
aggregates per day. Cheaper than the full event-detection pipeline.

The point of this module is *not* to label or analyze events — it is to give
the user a fast index so they can manually pick interesting days.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd

from qabyss.provider.abyss_api import AbyssAPI


@dataclass
class DayCurateConfig:
    interval: str = "5m"
    universe_name: str = "historical_download"
    thresholds_pct: tuple[float, ...] = (0.10, 0.20, 0.50, 1.00)
    min_coverage_ratio: float = 0.97
    context_symbols: tuple[str, ...] = ("BTCUSDT", "ETHUSDT")


def _utc_midnight(date: str | datetime) -> datetime:
    if isinstance(date, datetime):
        dt = date
    else:
        dt = datetime.fromisoformat(str(date))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def scan_days(
    api: AbyssAPI,
    *,
    start: str | datetime,
    end: str | datetime,
    cfg: DayCurateConfig = DayCurateConfig(),
) -> pd.DataFrame:
    """Return one row per UTC day in [start, end) with breadth/concentration metrics.

    Method: read 5m closes for the universe over [start - 1d, end), compute
    rolling 24h % change per symbol, then aggregate per UTC day.
    """
    start_utc = _utc_midnight(start)
    end_utc = _utc_midnight(end)
    if end_utc <= start_utc:
        raise ValueError("end must be strictly after start")

    universe = api.symbols_in_universe(cfg.universe_name)
    bars_per_24h = 288  # 5m
    preroll_start = start_utc - timedelta(days=1)

    bars = api.read_klines_many(
        symbols=universe,
        interval=cfg.interval,
        start=preroll_start,
        end=end_utc,
        columns=["open_time", "close"],
        timestamp_mode="datetime",
        numeric_mode="float64",
    )
    if bars.empty:
        return pd.DataFrame()

    bars = bars.sort_values(["symbol", "open_time"], kind="stable")
    grp = bars.groupby("symbol", sort=False)["close"]
    bars["close_24h_ago"] = grp.shift(bars_per_24h)
    valid = bars["close_24h_ago"] > 0
    bars["pct_change_24h"] = pd.Series(
        bars["close"].to_numpy() / bars["close_24h_ago"].where(valid).to_numpy() - 1.0,
        index=bars.index,
    )
    bars["utc_day"] = bars["open_time"].dt.floor("D")
    # Restrict to days inside the requested range
    in_range = (bars["utc_day"] >= start_utc) & (bars["utc_day"] < end_utc)
    bars = bars[in_range]

    per_sym_day = (
        bars.dropna(subset=["pct_change_24h"])
        .groupby(["utc_day", "symbol"], sort=False)["pct_change_24h"]
        .agg(["max", "min"])
        .reset_index()
    )

    rows = []
    days_index = pd.date_range(start_utc, end_utc - timedelta(days=1), freq="D", tz="UTC")
    for utc_day in days_index:
        sub = per_sym_day[per_sym_day["utc_day"] == utc_day]
        if sub.empty:
            rows.append({"utc_day": utc_day, "rankable_symbols": 0})
            continue
        n = len(sub)
        row = {
            "utc_day": utc_day,
            "rankable_symbols": n,
            "max_24h_pct_top": float(sub["max"].max()),
            "max_24h_pct_top10_median": float(sub["max"].nlargest(10).median()),
            "median_max_24h_pct": float(sub["max"].median()),
            "mean_max_24h_pct": float(sub["max"].mean()),
            "fraction_up_5pct": float((sub["max"] >= 0.05).mean()),
            "fraction_down_5pct": float((sub["min"] <= -0.05).mean()),
        }
        for thr in cfg.thresholds_pct:
            row[f"count_at_{int(thr*100)}pct"] = int((sub["max"] >= thr).sum())
        # Top mover identity
        top_idx = sub["max"].idxmax()
        row["top_symbol"] = sub.at[top_idx, "symbol"]
        row["top_symbol_max_24h_pct"] = float(sub.at[top_idx, "max"])
        # Context: BTC / ETH max 24h change on the day (if rankable)
        for ctx in cfg.context_symbols:
            ctx_row = sub[sub["symbol"] == ctx]
            if not ctx_row.empty:
                row[f"{ctx.lower()}_max_24h_pct"] = float(ctx_row["max"].iloc[0])
                row[f"{ctx.lower()}_min_24h_pct"] = float(ctx_row["min"].iloc[0])
            else:
                row[f"{ctx.lower()}_max_24h_pct"] = float("nan")
                row[f"{ctx.lower()}_min_24h_pct"] = float("nan")
        rows.append(row)

    return pd.DataFrame(rows)


def regime_tag(row: pd.Series) -> str:
    """Heuristic tag for a day's regime. Loose; for user shortlisting only.

    Order matters: more specific / extreme tags win. A day flagged "extreme_pumps"
    might also satisfy "many_big_movers", but the more informative tag returns.
    """
    rank_n = row.get("rankable_symbols", 0)
    if rank_n == 0:
        return "no_data"
    breadth_up = row.get("fraction_up_5pct", 0.0) or 0.0
    breadth_down = row.get("fraction_down_5pct", 0.0) or 0.0
    count20 = row.get("count_at_20pct", 0) or 0
    count50 = row.get("count_at_50pct", 0) or 0
    count100 = row.get("count_at_100pct", 0) or 0
    top = row.get("max_24h_pct_top", 0.0) or 0.0
    btc = row.get("btcusdt_max_24h_pct", 0.0) or 0.0

    # Extreme/specific tags first
    if count100 >= 5:
        return "extreme_pumps"
    if breadth_down >= 0.40 and breadth_up < 0.10:
        return "broad_bear"
    if breadth_up >= 0.40 and breadth_down < 0.10 and btc >= 0.03:
        return "broad_bull_btc_led"
    if breadth_up >= 0.40 and breadth_down < 0.10:
        return "broad_bull"
    if count50 >= 15:
        return "heavy_rally"
    if count50 >= 5:
        return "many_big_movers"
    if count20 >= 20:
        return "wide_rally"
    if top >= 0.50 and count20 <= 5:
        return "single_mover"
    if count20 >= 5:
        return "narrow_rally"
    if breadth_up >= 0.20 and breadth_down >= 0.20:
        return "mixed_chop"
    if breadth_up < 0.10 and breadth_down < 0.10:
        return "quiet"
    return "mixed"


def with_regime_tags(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return summary
    out = summary.copy()
    out["regime"] = out.apply(regime_tag, axis=1)
    return out
