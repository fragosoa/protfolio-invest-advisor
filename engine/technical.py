"""Technical-structure engine — Component #7.

Computes RSI, MACD, ADX, EMA(50/200), breakout detection, and consolidation
patterns from OHLCV DataFrames. All functions are pure (no side effects) and
return numeric results or structured dicts ready for scoring.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from engine.config import RSI_PERIOD, MACD_FAST, MACD_SLOW, MACD_SIGNAL, ADX_PERIOD, EMA_SHORT, EMA_LONG


# ── Low-level helpers ──────────────────────────────────────────────────────────

def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def compute_rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    delta = close.diff()
    gain  = delta.clip(lower=0)
    loss  = (-delta).clip(lower=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs  = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi


def compute_macd(close: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Returns (macd_line, signal_line, histogram)."""
    fast   = _ema(close, MACD_FAST)
    slow   = _ema(close, MACD_SLOW)
    macd   = fast - slow
    signal = _ema(macd, MACD_SIGNAL)
    hist   = macd - signal
    return macd, signal, hist


def compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = ADX_PERIOD) -> pd.Series:
    """Average Directional Index (ADX)."""
    tr  = pd.concat([high - low,
                     (high - close.shift()).abs(),
                     (low  - close.shift()).abs()], axis=1).max(axis=1)
    dm_pos = (high.diff()).clip(lower=0)
    dm_neg = (-low.diff()).clip(lower=0)
    # Zero out when the other direction is larger
    mask = dm_pos >= dm_neg
    dm_pos = dm_pos.where(mask, 0)
    dm_neg = dm_neg.where(~mask, 0)

    atr   = tr.ewm(alpha=1 / period, adjust=False).mean()
    di_pos = 100 * dm_pos.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan)
    di_neg = 100 * dm_neg.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan)
    dx    = 100 * (di_pos - di_neg).abs() / (di_pos + di_neg).replace(0, np.nan)
    adx   = dx.ewm(alpha=1 / period, adjust=False).mean()
    return adx


def compute_ema(close: pd.Series, span: int) -> pd.Series:
    return _ema(close, span)


# ── High-level analysis ────────────────────────────────────────────────────────

def analyze(df: pd.DataFrame) -> dict:
    """
    Run full technical analysis on an OHLCV DataFrame (6mo daily preferred).

    Returns a dict with all indicator values and pattern flags, plus a
    ``score`` (0–10) suitable for use as S6 in the composite.
    """
    if df is None or len(df) < 30:
        return {"score": 5.0, "note": "insufficient data"}

    close  = df["Close"]
    high   = df["High"]
    low    = df["Low"]
    volume = df["Volume"]

    last_close = float(close.iloc[-1])

    # RSI
    rsi_series = compute_rsi(close)
    rsi = float(rsi_series.iloc[-1]) if len(rsi_series) else 50.0

    # MACD
    macd_line, signal_line, hist = compute_macd(close)
    macd_val    = float(macd_line.iloc[-1])  if len(macd_line)  else 0.0
    hist_val    = float(hist.iloc[-1])       if len(hist)       else 0.0
    hist_prev   = float(hist.iloc[-2])       if len(hist) > 1   else hist_val
    macd_cross  = macd_val > float(signal_line.iloc[-1]) if len(signal_line) else False
    hist_rising = hist_val > hist_prev

    # ADX
    adx_series = compute_adx(high, low, close)
    adx = float(adx_series.iloc[-1]) if len(adx_series) else 20.0

    # EMA 50 / 200
    ema50_series  = compute_ema(close, EMA_SHORT)  if len(close) >= EMA_SHORT  else pd.Series(dtype=float)
    ema200_series = compute_ema(close, EMA_LONG)   if len(close) >= EMA_LONG   else pd.Series(dtype=float)

    ema50  = float(ema50_series.iloc[-1])  if len(ema50_series)  else float("nan")
    ema200 = float(ema200_series.iloc[-1]) if len(ema200_series) else float("nan")

    above_ema50  = last_close > ema50  if not pd.isna(ema50)  else None
    above_ema200 = last_close > ema200 if not pd.isna(ema200) else None

    # Breakout: close > 20-bar high on above-average volume
    roll_high20  = high.rolling(20).max().shift(1)
    avg_vol      = volume.rolling(20).mean()
    breakout     = bool(last_close > float(roll_high20.iloc[-1]) and
                        float(volume.iloc[-1]) > float(avg_vol.iloc[-1])) \
                   if len(close) >= 21 else False

    # Consolidation: ATR shrinking (last 5 bars vs prior 10)
    tr = pd.concat([high - low,
                    (high - close.shift()).abs(),
                    (low  - close.shift()).abs()], axis=1).max(axis=1)
    recent_atr = float(tr.iloc[-5:].mean())  if len(tr) >= 5  else float("nan")
    prior_atr  = float(tr.iloc[-15:-5].mean()) if len(tr) >= 15 else float("nan")
    consolidating = (recent_atr < prior_atr * 0.8) if not (pd.isna(recent_atr) or pd.isna(prior_atr)) else False

    # Support / resistance bands (rolling 20-bar)
    support    = float(low.rolling(20).min().iloc[-1])  if len(low)  >= 20 else float("nan")
    resistance = float(high.rolling(20).max().iloc[-1]) if len(high) >= 20 else float("nan")
    near_support    = (last_close - support)    / last_close < 0.02 if not pd.isna(support)    else False
    near_resistance = (resistance - last_close) / last_close < 0.02 if not pd.isna(resistance) else False

    # ── Score S6 (0–10) ────────────────────────────────────────────────────────
    score = 5.0

    # RSI contribution
    if rsi < 30:
        score += 0.5   # oversold — potential bounce
    elif 50 <= rsi <= 70:
        score += 1.0   # healthy bullish zone
    elif rsi > 80:
        score -= 1.5   # overbought
    elif rsi < 40:
        score -= 0.5

    # MACD
    if macd_cross and hist_rising:
        score += 1.5
    elif macd_cross:
        score += 0.75
    elif not macd_cross and not hist_rising:
        score -= 1.0

    # ADX (trend strength)
    if adx > 40:
        score += 1.0   # strong trend
    elif adx > 25:
        score += 0.5
    elif adx < 15:
        score -= 0.5   # trendless

    # EMA position
    if above_ema50 is True:
        score += 0.5
    elif above_ema50 is False:
        score -= 0.5
    if above_ema200 is True:
        score += 0.5
    elif above_ema200 is False:
        score -= 0.5

    # Breakout bonus
    if breakout:
        score += 1.0

    # Near resistance = negative (upside limited)
    if near_resistance:
        score -= 0.5

    score = max(0.0, min(10.0, round(score, 2)))

    return {
        "score":          score,
        "rsi":            round(rsi, 2),
        "macd":           round(macd_val, 4),
        "macd_hist":      round(hist_val, 4),
        "macd_bullish":   macd_cross and hist_rising,
        "adx":            round(adx, 2),
        "ema50":          round(ema50, 2)  if not pd.isna(ema50)  else None,
        "ema200":         round(ema200, 2) if not pd.isna(ema200) else None,
        "above_ema50":    above_ema50,
        "above_ema200":   above_ema200,
        "breakout":       breakout,
        "consolidating":  consolidating,
        "support":        round(support, 2)    if not pd.isna(support)    else None,
        "resistance":     round(resistance, 2) if not pd.isna(resistance) else None,
        "near_support":   near_support,
        "near_resistance": near_resistance,
    }
