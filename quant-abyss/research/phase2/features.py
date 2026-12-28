"""Feature engine.

Adds per-bar derived features, per-symbol trajectory features, per-symbol rolling
z-scores (look-ahead-free), 24h-window state, and cross-sectional gainer-rank
features to a tidy bars frame.

All z-scores use the LOOKBACK convention:
    z[t] = (x[t] - mean(x[t-W:t])) / std(x[t-W:t])
so the current bar is excluded from its own normalization (no leakage).

Z-score windows on 5m bars:
    short  = 72 bars  = 6h
    long   = 864 bars = 72h

The expert chat used the 6h window; the phase-2 spec uses 72h. We compute both
and report sensitivity downstream.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class FeatureConfig:
    interval: str = "5m"
    short_window_bars: int = 72        # 6h on 5m
    long_window_bars: int = 864        # 72h on 5m
    short_window_label: str = "6h"
    long_window_label: str = "72h"
    bars_per_24h: int = 288            # 24h on 5m
    bars_per_1h: int = 12              # 1h on 5m

    @property
    def z_columns(self) -> tuple[str, ...]:
        return (
            "volume",
            "count",
            "quote_volume",
            "ats_usd",
            "range_pct",
            "body_pct",
            "buy_pressure",
            "bp_excess",
        )


# ---------------------------------------------------------------------------
# Per-bar derived features
# ---------------------------------------------------------------------------


def add_derived(bars: pd.DataFrame) -> pd.DataFrame:
    """Add per-bar features that don't need rolling windows or cross-bar context."""
    df = bars.copy()
    open_ = df["open"].astype("float64")
    high = df["high"].astype("float64")
    low = df["low"].astype("float64")
    close = df["close"].astype("float64")
    vol = df["volume"].astype("float64")
    qvol = df["quote_volume"].astype("float64")
    cnt = df["count"].astype("float64")
    tbv = df["taker_buy_volume"].astype("float64")
    tbqv = df["taker_buy_quote_volume"].astype("float64")

    # Prices
    df["vwap"] = np.where(vol > 0, qvol / vol, np.nan)

    # Average trade size in USD quote terms (the discriminator between whales and retail)
    df["ats_usd"] = np.where(cnt > 0, qvol / cnt, np.nan)

    # Buy pressure: taker buys as a share of total quote volume in [0, 1]
    df["buy_pressure"] = np.where(qvol > 0, tbqv / qvol, np.nan)
    df["bp_excess"] = df["buy_pressure"] - 0.5

    # Taker buy in base terms too (alternative normalization)
    df["taker_buy_ratio_base"] = np.where(vol > 0, tbv / vol, np.nan)

    # Range and body sized to open
    df["range_pct"] = np.where(open_ > 0, (high - low) / open_, np.nan)
    df["body_pct"] = np.where(open_ > 0, (close - open_) / open_, np.nan)
    df["upper_wick_pct"] = np.where(
        open_ > 0, (high - np.maximum(open_, close)) / open_, np.nan
    )
    df["lower_wick_pct"] = np.where(
        open_ > 0, (np.minimum(open_, close) - low) / open_, np.nan
    )

    # Close position within bar: 0 = at low, 1 = at high, default 0.5 if no range
    span = high - low
    df["close_position"] = np.where(span > 0, (close - low) / span, 0.5)

    # VWAP position within bar: where in the bar did volume cluster?
    df["vwap_position"] = np.where(span > 0, (df["vwap"] - low) / span, 0.5)

    # Direction flags
    df["is_green"] = (close > open_).astype(np.int8)
    df["is_red"] = (close < open_).astype(np.int8)
    df["is_doji"] = (close == open_).astype(np.int8)

    return df


# ---------------------------------------------------------------------------
# Per-symbol trajectory (returns + run-length)
# ---------------------------------------------------------------------------


def add_trajectory(
    bars: pd.DataFrame,
    *,
    cfg: FeatureConfig = FeatureConfig(),
    return_horizons: tuple[int, ...] = (1, 3, 6, 12, 24, 72, 288),
) -> pd.DataFrame:
    """Add per-symbol return horizons and consecutive-direction run-length."""
    df = bars.sort_values(["symbol", "open_time"], kind="stable").copy()
    close = df["close"].astype("float64")
    grp_close = df.groupby("symbol", sort=False)["close"]

    # Log return at native bar resolution (one bar = one step)
    prev = grp_close.shift(1)
    df["log_return"] = np.log(close / prev)

    # Forward-shifted returns (price now / price k bars ago - 1)
    for k in return_horizons:
        df[f"ret_{k}b"] = close / grp_close.shift(k) - 1.0

    # Consecutive-green / consecutive-red run lengths ending at current bar
    is_green = df["is_green"].astype(np.int8)
    is_red = df["is_red"].astype(np.int8)
    df["consec_green"] = _run_length(df, is_green)
    df["consec_red"] = _run_length(df, is_red)

    return df


def _run_length(df: pd.DataFrame, flag: pd.Series) -> pd.Series:
    """Per-symbol consecutive-True run length of a 0/1 flag ending at current bar."""
    out = np.zeros(len(df), dtype=np.int32)
    sym = df["symbol"].to_numpy()
    arr = flag.to_numpy()
    prev_sym = None
    run = 0
    for i in range(len(df)):
        if sym[i] != prev_sym:
            run = 0
            prev_sym = sym[i]
        if arr[i] == 1:
            run += 1
        else:
            run = 0
        out[i] = run
    return pd.Series(out, index=df.index, name=flag.name)


# ---------------------------------------------------------------------------
# Per-symbol rolling z-scores (look-ahead-free)
# ---------------------------------------------------------------------------


def add_rolling_z(
    bars: pd.DataFrame,
    *,
    columns: Iterable[str],
    window_bars: int,
    label: str,
    min_periods_ratio: float = 0.25,
) -> pd.DataFrame:
    """Add rolling z-scores per symbol over a lookback window.

    z[t] = (x[t] - mean(x[t-W:t])) / std(x[t-W:t])

    min_periods = max(20, window_bars * min_periods_ratio)
    Output columns: f"{col}_z_{label}".
    """
    df = bars.sort_values(["symbol", "open_time"], kind="stable").copy()
    min_periods = max(20, int(window_bars * min_periods_ratio))

    for col in columns:
        if col not in df.columns:
            continue
        series = df[col].astype("float64")
        grouped = series.groupby(df["symbol"], sort=False)
        shifted = grouped.shift(1)
        rolled = shifted.groupby(df["symbol"], sort=False).rolling(
            window_bars, min_periods=min_periods
        )
        mean = rolled.mean().reset_index(level=0, drop=True)
        std = rolled.std().reset_index(level=0, drop=True)
        std = std.where(std > 0)
        df[f"{col}_z_{label}"] = (series - mean) / std

    return df


# ---------------------------------------------------------------------------
# Per-symbol 24h state (rolling window aggregates that match Binance's 24h view)
# ---------------------------------------------------------------------------


def add_state_24h(
    bars: pd.DataFrame,
    *,
    cfg: FeatureConfig = FeatureConfig(),
) -> pd.DataFrame:
    """Add 24h rolling aggregates per symbol: high, low, change%, sums, position-in-range."""
    df = bars.sort_values(["symbol", "open_time"], kind="stable").copy()
    win = cfg.bars_per_24h
    min_p = win // 4  # need at least 6h of bars for a sensible 24h state

    grp = df.groupby("symbol", sort=False)
    close = df["close"].astype("float64")

    df["close_24h_ago"] = grp["close"].shift(win - 1)  # close `win-1` bars ago (inclusive 24h window)
    df["high_24h"] = grp["high"].rolling(win, min_periods=min_p).max().reset_index(level=0, drop=True)
    df["low_24h"] = grp["low"].rolling(win, min_periods=min_p).min().reset_index(level=0, drop=True)
    df["volume_24h"] = grp["volume"].rolling(win, min_periods=min_p).sum().reset_index(level=0, drop=True)
    df["quote_volume_24h"] = grp["quote_volume"].rolling(win, min_periods=min_p).sum().reset_index(level=0, drop=True)
    df["count_24h"] = grp["count"].rolling(win, min_periods=min_p).sum().reset_index(level=0, drop=True)
    df["taker_buy_quote_24h"] = grp["taker_buy_quote_volume"].rolling(win, min_periods=min_p).sum().reset_index(level=0, drop=True)

    df["price_change_pct_24h"] = np.where(
        df["close_24h_ago"] > 0,
        close / df["close_24h_ago"] - 1.0,
        np.nan,
    )
    df["range_pct_24h"] = np.where(
        df["low_24h"] > 0,
        df["high_24h"] / df["low_24h"] - 1.0,
        np.nan,
    )
    span_24h = df["high_24h"] - df["low_24h"]
    df["pos_in_range_24h"] = np.where(
        span_24h > 0, (close - df["low_24h"]) / span_24h, np.nan
    )
    df["buy_pressure_24h"] = np.where(
        df["quote_volume_24h"] > 0,
        df["taker_buy_quote_24h"] / df["quote_volume_24h"],
        np.nan,
    )
    df["ats_24h_usd"] = np.where(
        df["count_24h"] > 0, df["quote_volume_24h"] / df["count_24h"], np.nan
    )
    return df


# ---------------------------------------------------------------------------
# Cross-sectional gainer rank
# ---------------------------------------------------------------------------


def add_cross_sectional_rank(
    bars: pd.DataFrame,
    *,
    cfg: FeatureConfig = FeatureConfig(),
    min_coverage_ratio: float = 0.97,
) -> pd.DataFrame:
    """Rank symbols at each open_time by 24h % change, plus rank velocity.

    Requires `price_change_pct_24h` already present (i.e., add_state_24h ran).
    Only symbols with `close_24h_ago` available are ranked.
    """
    if "price_change_pct_24h" not in bars.columns:
        raise ValueError("call add_state_24h(...) before add_cross_sectional_rank(...)")
    df = bars.copy()
    valid = df["close_24h_ago"].notna() & df["price_change_pct_24h"].notna()
    # Rank within each timestamp; descending → 1 = top gainer
    ranks = (
        df.loc[valid]
        .groupby("open_time", sort=False)["price_change_pct_24h"]
        .rank(method="min", ascending=False)
    )
    df["gainer_rank"] = ranks
    # Universe size (number of rankable symbols at each timestamp)
    sizes = df.loc[valid].groupby("open_time", sort=False)["price_change_pct_24h"].transform("size")
    df.loc[valid, "universe_rankable"] = sizes
    df["rank_pct"] = df["gainer_rank"] / df["universe_rankable"]

    # Rank velocity: change in rank over 1h. NEGATIVE = climbing up (good).
    # We need per-symbol shift; sort first.
    df = df.sort_values(["symbol", "open_time"], kind="stable")
    rank_lag = df.groupby("symbol", sort=False)["gainer_rank"].shift(cfg.bars_per_1h)
    df["rank_velocity_1h"] = rank_lag - df["gainer_rank"]  # +ve = climbed (rank went down)
    rank_lag_15m = df.groupby("symbol", sort=False)["gainer_rank"].shift(3)
    df["rank_velocity_15m"] = rank_lag_15m - df["gainer_rank"]

    return df


# ---------------------------------------------------------------------------
# Quality metrics: ER, body-dominance, ATR, regression — adapted from the
# visualize_chart/anchor_research framework. These measure HOW WELL bars are
# stacking up over a rolling window — clean trend vs chop.
# ---------------------------------------------------------------------------


def _wilder_atr_per_symbol(group: pd.DataFrame, period: int = 14) -> pd.Series:
    """Wilder's ATR for one symbol's bars (assumed sorted by open_time)."""
    high = group["high"].astype(float).to_numpy()
    low = group["low"].astype(float).to_numpy()
    close = group["close"].astype(float).to_numpy()
    if len(close) == 0:
        return pd.Series([], index=group.index, dtype=float)
    prev_close = np.empty_like(close)
    prev_close[0] = close[0]
    prev_close[1:] = close[:-1]
    tr = np.maximum.reduce([high - low, np.abs(high - prev_close), np.abs(low - prev_close)])
    atr = np.empty_like(tr)
    if len(tr) <= period:
        # expanding mean of TR for full series if too short for Wilder seeding
        cumulative = np.cumsum(tr)
        denom = np.arange(1, len(tr) + 1, dtype=float)
        atr[:] = cumulative / denom
        return pd.Series(atr, index=group.index)
    atr[:period] = np.cumsum(tr[:period]) / np.arange(1, period + 1, dtype=float)
    for i in range(period, len(tr)):
        atr[i] = ((period - 1) * atr[i - 1] + tr[i]) / float(period)
    return pd.Series(atr, index=group.index)


def add_atr(bars: pd.DataFrame, *, period: int = 14, label: str = "14") -> pd.DataFrame:
    df = bars.sort_values(["symbol", "open_time"], kind="stable").copy()
    out_col = f"atr_{label}"
    df[out_col] = (
        df.groupby("symbol", sort=False, group_keys=False)
        .apply(lambda g: _wilder_atr_per_symbol(g, period=period))
    )
    return df


def _rolling_efficiency_ratio(close: pd.Series, n: int) -> pd.Series:
    """Kaufman's Efficiency Ratio over a rolling N-bar window.

    ER[t] = |close[t] - close[t-n]| / sum(|close[i] - close[i-1]|) over [t-n+1, t]
    Range [0, 1]: 1 = pure directional move, 0 = pure noise.
    """
    abs_diff = close.diff().abs()
    numerator = (close - close.shift(n)).abs()
    denominator = abs_diff.rolling(n, min_periods=max(2, n // 2)).sum()
    return numerator / denominator.replace(0, np.nan)


def _rolling_body_dom(body: pd.Series, n: int, epsilon: float = 1e-12) -> pd.Series:
    """Body-dominance over rolling N bars.

    body_dom = sum(body) / sum(|body|), range [-1, 1].
    """
    num = body.rolling(n, min_periods=max(2, n // 2)).sum()
    den = body.abs().rolling(n, min_periods=max(2, n // 2)).sum() + epsilon
    return num / den


def _rolling_bull_share(body: pd.Series, n: int, epsilon: float = 1e-12) -> pd.Series:
    bull = body.clip(lower=0.0)
    num = bull.rolling(n, min_periods=max(2, n // 2)).sum()
    den = body.abs().rolling(n, min_periods=max(2, n // 2)).sum() + epsilon
    return num / den


def _rolling_regression_r2_slope(close: pd.Series, n: int) -> tuple[pd.Series, pd.Series]:
    """Rolling OLS regression of close vs bar index over N bars.

    Returns (r2, slope). Slope is in price units per bar. Vectorized via rolling.apply.
    """
    def _slope(window: np.ndarray) -> float:
        if len(window) < 3 or not np.isfinite(window).all():
            return np.nan
        x = np.arange(len(window), dtype=float)
        x_bar = x.mean()
        y_bar = window.mean()
        denom = float(np.sum((x - x_bar) ** 2))
        if denom <= 0:
            return np.nan
        return float(np.sum((x - x_bar) * (window - y_bar)) / denom)

    def _r2(window: np.ndarray) -> float:
        if len(window) < 3 or not np.isfinite(window).all():
            return np.nan
        x = np.arange(len(window), dtype=float)
        x_bar = x.mean()
        y_bar = window.mean()
        denom = float(np.sum((x - x_bar) ** 2))
        if denom <= 0:
            return np.nan
        beta = float(np.sum((x - x_bar) * (window - y_bar)) / denom)
        alpha = y_bar - beta * x_bar
        fitted = alpha + beta * x
        ss_res = float(np.sum((window - fitted) ** 2))
        ss_tot = float(np.sum((window - y_bar) ** 2))
        if ss_tot <= 0:
            return 1.0
        return max(0.0, min(1.0, 1.0 - ss_res / ss_tot))

    slope = close.rolling(n, min_periods=max(3, n // 2)).apply(_slope, raw=True)
    r2 = close.rolling(n, min_periods=max(3, n // 2)).apply(_r2, raw=True)
    return r2, slope


def _rolling_per_symbol(series: pd.Series, sym: pd.Series, n: int, op: str, min_periods: int) -> pd.Series:
    """Generic per-symbol rolling aggregation. op in {'sum', 'mean', 'max', 'min', 'median'}."""
    grouped = series.groupby(sym, sort=False).rolling(n, min_periods=min_periods)
    out = getattr(grouped, op)().reset_index(level=0, drop=True)
    return out


def add_quality_metrics(
    bars: pd.DataFrame,
    *,
    windows: tuple[int, ...] = (12, 24, 48),
    do_regression: bool = True,
) -> pd.DataFrame:
    """Add per-symbol rolling quality metrics: ER, body_dom, body_energy_atr,
    z_displacement, regression r2/slope_atr. Vectorized per-column to avoid
    groupby-apply DataFrame reconstruction.
    """
    df = bars.sort_values(["symbol", "open_time"], kind="stable").reset_index(drop=True).copy()
    if "atr_14" not in df.columns:
        df = add_atr(df, period=14, label="14")

    df["body"] = df["close"] - df["open"]
    df["abs_body"] = df["body"].abs()

    sym = df["symbol"]
    close = df["close"].astype("float64")
    body = df["body"].astype("float64")
    abs_body = df["abs_body"].astype("float64")
    atr = df["atr_14"].astype("float64").replace(0, np.nan)

    # |Δclose| for ER denominator: per-symbol diff
    close_diff_abs = close.groupby(sym, sort=False).diff().abs()

    for n in windows:
        min_p = max(3, n // 2)

        # Net move over N bars: close[t] - close[t-N], per symbol
        close_shift_n = close.groupby(sym, sort=False).shift(n)
        net_move = close - close_shift_n
        net_move_abs = net_move.abs()

        # ER denominator: rolling sum of |Δclose| per symbol
        er_denom = _rolling_per_symbol(close_diff_abs, sym, n, "sum", min_p)
        df[f"er_{n}b"] = net_move_abs / er_denom.replace(0, np.nan)

        # Body dominance: net body / abs body
        body_sum = _rolling_per_symbol(body, sym, n, "sum", min_p)
        abs_body_sum = _rolling_per_symbol(abs_body, sym, n, "sum", min_p)
        df[f"body_dom_{n}b"] = body_sum / (abs_body_sum.replace(0, np.nan))

        # Bull share: sum of positive bodies / abs body sum
        bull_body = body.clip(lower=0.0)
        bull_sum = _rolling_per_symbol(bull_body, sym, n, "sum", min_p)
        df[f"bull_share_{n}b"] = bull_sum / (abs_body_sum.replace(0, np.nan))

        # Body energy in ATR units: abs body sum / atr_now
        df[f"body_energy_atr_{n}b"] = abs_body_sum / atr

        # Z-displacement: net move / atr_now
        df[f"z_displacement_{n}b"] = net_move / atr

        # Regression on the two smallest windows only (heavier compute)
        if do_regression and n in (12, 24):
            r2_vals = np.full(len(df), np.nan, dtype=float)
            slope_vals = np.full(len(df), np.nan, dtype=float)
            for s, g in df.groupby("symbol", sort=False):
                s_close = g["close"].astype("float64").to_numpy()
                if len(s_close) < n:
                    continue
                r2_arr, slope_arr = _vectorized_rolling_regression(s_close, n)
                idx = g.index.to_numpy()
                r2_vals[idx] = r2_arr
                slope_vals[idx] = slope_arr
            df[f"reg_r2_{n}b"] = r2_vals
            df[f"reg_slope_atr_{n}b"] = slope_vals / atr.to_numpy()

    return df


def _vectorized_rolling_regression(y: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Rolling OLS regression of y on x = [0..n-1] over length-n windows.

    Returns (r2, slope) arrays of same length as y. Positions < n-1 are NaN.
    Uses the fact that x is fixed across windows: sum_x = n(n-1)/2,
    sum_x2_centered = n(n^2-1)/12.
    """
    N = len(y)
    out_r2 = np.full(N, np.nan, dtype=float)
    out_slope = np.full(N, np.nan, dtype=float)
    if N < n:
        return out_r2, out_slope

    x = np.arange(n, dtype=float)
    x_bar = x.mean()
    x_centered = x - x_bar
    sxx = float(np.sum(x_centered**2))
    if sxx <= 0:
        return out_r2, out_slope

    for t in range(n - 1, N):
        window = y[t - n + 1 : t + 1]
        if not np.isfinite(window).all():
            continue
        y_bar = window.mean()
        y_centered = window - y_bar
        sxy = float(np.sum(x_centered * y_centered))
        beta = sxy / sxx
        fitted = y_bar + beta * x_centered
        ss_res = float(np.sum((window - fitted) ** 2))
        ss_tot = float(np.sum(y_centered**2))
        out_slope[t] = beta
        if ss_tot <= 0:
            out_r2[t] = 1.0
        else:
            out_r2[t] = max(0.0, min(1.0, 1.0 - ss_res / ss_tot))
    return out_r2, out_slope


def add_compression(
    bars: pd.DataFrame,
    *,
    short_window: int = 24,     # 2h compression measurement
    baseline_window: int = 144, # 12h baseline
) -> pd.DataFrame:
    """ATR-based compression detector.

    compression_ratio[t] = mean(atr_14, last short_window bars) / median(atr_14, last baseline_window bars)
    Lower = more compressed. Combined with a recent compression-high breakout, this
    captures the user's 'breakout above a long compression range' pattern.
    """
    df = bars.sort_values(["symbol", "open_time"], kind="stable").copy()
    if "atr_14" not in df.columns:
        df = add_atr(df, period=14, label="14")
    grp = df.groupby("symbol", sort=False)
    short_mean = grp["atr_14"].rolling(short_window, min_periods=short_window // 2).mean().reset_index(level=0, drop=True)
    long_median = grp["atr_14"].rolling(baseline_window, min_periods=baseline_window // 3).median().reset_index(level=0, drop=True)
    df[f"atr_compression_{short_window}b"] = short_mean / long_median.replace(0, np.nan)
    # Recent high (trailing baseline_window bars, excluding current)
    rolled_high = grp["high"].shift(1).groupby(df["symbol"], sort=False).rolling(baseline_window, min_periods=baseline_window // 3).max().reset_index(level=0, drop=True)
    df[f"compression_high_{baseline_window}b"] = rolled_high
    df[f"breakout_above_compression"] = (
        (df[f"atr_compression_{short_window}b"] < 0.8)
        & (df["close"] > df[f"compression_high_{baseline_window}b"])
    ).astype(float)
    return df


# ---------------------------------------------------------------------------
# Regime-change features (quiet baseline → surge transitions)
# ---------------------------------------------------------------------------


def _trailing_max_shifted(df: pd.DataFrame, col: str, window: int) -> pd.Series:
    """Per-symbol rolling MAX of col over the trailing `window` bars, shifted by 1
    so the current bar is excluded. Used to assert quietness *before* current bar.
    """
    grp = df.groupby("symbol", sort=False)[col]
    shifted = grp.shift(1)
    rolled = shifted.groupby(df["symbol"], sort=False).rolling(window, min_periods=max(4, window // 3))
    return rolled.max().reset_index(level=0, drop=True)


def add_regime_change(
    bars: pd.DataFrame,
    *,
    cfg: FeatureConfig = FeatureConfig(),
) -> pd.DataFrame:
    """Add boolean regime-change indicators: 'feature crossed threshold AND was quiet just before'.

    These encode the forensic insight that vol_z firing at the foot of a
    quiet->explosive transition is qualitatively different from vol_z firing
    during ongoing activity. The trailing-quiet window is a hard regime-change
    filter applied on top of the surge condition.
    """
    df = bars.sort_values(["symbol", "open_time"], kind="stable").copy()

    quiet_vol_z72_1h = _trailing_max_shifted(df, "volume_z_72h", window=12)
    quiet_vol_z72_2h = _trailing_max_shifted(df, "volume_z_72h", window=24)
    quiet_vol_z6_1h = _trailing_max_shifted(df, "volume_z_6h", window=12)
    quiet_cnt_z72_1h = _trailing_max_shifted(df, "count_z_72h", window=12)
    quiet_bp_1h = _trailing_max_shifted(df, "buy_pressure", window=12)
    quiet_range_z72_1h = _trailing_max_shifted(df, "range_pct_z_72h", window=12)

    # Regime-change variants on volume z (72h baseline)
    df["rc_volz72_5_q1h"] = ((df["volume_z_72h"] >= 5.0) & (quiet_vol_z72_1h < 1.0)).astype(float)
    df["rc_volz72_5_q2h"] = ((df["volume_z_72h"] >= 5.0) & (quiet_vol_z72_2h < 1.0)).astype(float)
    df["rc_volz72_3_q1h"] = ((df["volume_z_72h"] >= 3.0) & (quiet_vol_z72_1h < 1.0)).astype(float)
    df["rc_volz72_3_q1h_strict"] = ((df["volume_z_72h"] >= 3.0) & (quiet_vol_z72_1h < 0.5)).astype(float)

    # Regime-change on volume z (6h baseline)
    df["rc_volz6_5_q1h"] = ((df["volume_z_6h"] >= 5.0) & (quiet_vol_z6_1h < 1.0)).astype(float)
    df["rc_volz6_3_q1h"] = ((df["volume_z_6h"] >= 3.0) & (quiet_vol_z6_1h < 1.0)).astype(float)

    # Same condition AND positive bar return (up-side regime change)
    df["rc_volz72_3_q1h_up"] = (
        (df["volume_z_72h"] >= 3.0) & (quiet_vol_z72_1h < 1.0) & (df["log_return"] > 0)
    ).astype(float)
    df["rc_volz72_5_q1h_up"] = (
        (df["volume_z_72h"] >= 5.0) & (quiet_vol_z72_1h < 1.0) & (df["log_return"] > 0)
    ).astype(float)

    # Count z-score regime change (participant-breadth focused)
    df["rc_cntz72_3_q1h"] = ((df["count_z_72h"] >= 3.0) & (quiet_cnt_z72_1h < 1.0)).astype(float)

    # Range expansion from compression
    df["rc_rangez72_3_q1h"] = (
        (df["range_pct_z_72h"] >= 3.0) & (quiet_range_z72_1h < 1.0)
    ).astype(float)

    # Buy-pressure regime change: BP crossed high while had been neutral
    df["rc_bp_70_q1h"] = ((df["buy_pressure"] >= 0.70) & (quiet_bp_1h < 0.55)).astype(float)

    return df


# ---------------------------------------------------------------------------
# Quantile-relative features
# ---------------------------------------------------------------------------

# Features that benefit from per-symbol quantile normalization (i.e., they are
# regime-dependent in absolute terms, but their relative position within the
# symbol's own recent distribution is more stable).
DEFAULT_QUANTILE_FEATURES: tuple[str, ...] = (
    "reg_r2_12b", "reg_r2_24b",
    "reg_slope_atr_12b", "reg_slope_atr_24b",
    "body_dom_12b", "body_dom_24b",
    "er_12b", "er_24b",
    "bull_share_12b",
    "z_displacement_12b", "z_displacement_24b",
    "pos_in_range_24h",
    "atr_compression_24b",
)


def add_quantile_versions(
    bars: pd.DataFrame,
    *,
    columns: Iterable[str] = DEFAULT_QUANTILE_FEATURES,
    suffix: str = "_q",
) -> pd.DataFrame:
    """Add per-symbol percentile rank of each feature across the loaded chunk.

    For each bar t and feature f, output[t] = pct_rank(f[t]) within symbol s's
    distribution of f across all bars in the loaded chunk. Range [0, 1].

    This collapses regime-dependent absolute thresholds (e.g. r2 >= 0.45) into
    regime-relative ones (e.g. r2 in top 25% of this symbol's recent history).
    Computed across the whole chunk; for live deployment a rolling version
    would be needed but for research it's sufficient.
    """
    df = bars.copy()
    for col in columns:
        if col not in df.columns:
            continue
        df[f"{col}{suffix}"] = (
            df.groupby("symbol", sort=False)[col].rank(pct=True)
        )
    return df


# ---------------------------------------------------------------------------
# Top-level composition
# ---------------------------------------------------------------------------


def compute_features(
    bars: pd.DataFrame,
    *,
    cfg: FeatureConfig = FeatureConfig(),
) -> pd.DataFrame:
    """Compose the full feature pipeline. Returns a new DataFrame; bars is not mutated."""
    df = add_derived(bars)
    df = add_trajectory(df, cfg=cfg)
    df = add_rolling_z(
        df, columns=cfg.z_columns, window_bars=cfg.short_window_bars, label=cfg.short_window_label
    )
    df = add_rolling_z(
        df, columns=cfg.z_columns, window_bars=cfg.long_window_bars, label=cfg.long_window_label
    )
    df = add_state_24h(df, cfg=cfg)
    df = add_cross_sectional_rank(df, cfg=cfg)
    df = add_atr(df, period=14, label="14")
    df = add_quality_metrics(df, windows=(12, 24, 48))
    df = add_compression(df, short_window=24, baseline_window=144)
    df = add_regime_change(df, cfg=cfg)
    df = add_quantile_versions(df, columns=DEFAULT_QUANTILE_FEATURES)
    # Composite: regime-change + clean trend confirmation
    rc_cols_to_combine = [
        ("rc_volz72_3_q1h", "er_12b", "body_dom_12b", 0.4, 0.3),
        ("rc_volz72_5_q1h", "er_12b", "body_dom_12b", 0.4, 0.3),
        ("rc_bp_70_q1h", "er_12b", "body_dom_12b", 0.4, 0.3),
    ]
    for rc_col, er_col, bd_col, er_thr, bd_thr in rc_cols_to_combine:
        if rc_col in df.columns and er_col in df.columns and bd_col in df.columns:
            new_col = f"{rc_col}_AND_quality"
            df[new_col] = (
                (df[rc_col] > 0.5) & (df[er_col] >= er_thr) & (df[bd_col] >= bd_thr)
            ).astype(float)
    df = df.reset_index(drop=True)
    return df
