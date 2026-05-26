"""Risk-adjusted performance metrics — Component #3.

Sharpe, Sortino, Calmar, Max Drawdown, ATR, and a composite risk score.
All functions operate on a pandas Series or DataFrame of daily OHLCV data.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from engine.config import ATR_PERIOD

TRADING_DAYS = 252


def _daily_returns(close: pd.Series) -> pd.Series:
    return close.pct_change().dropna()


def sharpe(close: pd.Series, risk_free: float = 0.0) -> float:
    r = _daily_returns(close)
    if len(r) < 5 or r.std() == 0:
        return 0.0
    excess = r - risk_free / TRADING_DAYS
    return float((excess.mean() / excess.std()) * np.sqrt(TRADING_DAYS))


def sortino(close: pd.Series, risk_free: float = 0.0) -> float:
    r = _daily_returns(close)
    if len(r) < 5:
        return 0.0
    excess = r - risk_free / TRADING_DAYS
    downside = excess[excess < 0]
    if len(downside) == 0 or downside.std() == 0:
        return 10.0  # no losing days
    return float((excess.mean() / downside.std()) * np.sqrt(TRADING_DAYS))


def max_drawdown(close: pd.Series) -> float:
    """Returns max drawdown as a positive fraction (e.g. 0.25 = −25 %)."""
    if len(close) < 2:
        return 0.0
    roll_max = close.cummax()
    dd = (close - roll_max) / roll_max
    return float(abs(dd.min()))


def calmar(close: pd.Series) -> float:
    md = max_drawdown(close)
    if md == 0:
        return 0.0
    r = _daily_returns(close)
    ann_return = float((1 + r.mean()) ** TRADING_DAYS - 1)
    return ann_return / md


def atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> float:
    """Average True Range — returns the most recent ATR value."""
    if df is None or len(df) < period + 1:
        return float("nan")
    high, low, close = df["High"], df["Low"], df["Close"]
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low  - close.shift()).abs(),
    ], axis=1).max(axis=1)
    return float(tr.rolling(period).mean().iloc[-1])


def atr_pct(df: pd.DataFrame, period: int = ATR_PERIOD) -> float:
    """ATR expressed as % of last close price."""
    a = atr(df, period)
    if pd.isna(a):
        return float("nan")
    last = float(df["Close"].iloc[-1])
    return (a / last * 100) if last else float("nan")


def score_risk(df6mo: pd.DataFrame) -> float:
    """
    Composite risk score S10 (0–10).

    High Sharpe + low drawdown = high score.
    High volatility / bad Sharpe = low score.
    """
    if df6mo is None or len(df6mo) < 20:
        return 5.0

    close = df6mo["Close"]
    sh    = sharpe(close)
    so    = sortino(close)
    md    = max_drawdown(close)
    atr_p = atr_pct(df6mo)

    score = 5.0

    # Sharpe contribution
    if sh > 2.0:
        score += 2.0
    elif sh > 1.0:
        score += 1.0
    elif sh > 0.5:
        score += 0.5
    elif sh < 0:
        score -= 1.5
    elif sh < 0.25:
        score -= 0.5

    # Sortino (penalizes downside more harshly)
    if so > 2.5:
        score += 1.0
    elif so < 0:
        score -= 1.0

    # Max drawdown penalty
    if md > 0.40:
        score -= 2.0
    elif md > 0.25:
        score -= 1.0
    elif md > 0.15:
        score -= 0.5
    elif md < 0.08:
        score += 0.5

    # ATR % penalty (extreme volatility)
    if not pd.isna(atr_p):
        if atr_p > 5.0:
            score -= 1.0
        elif atr_p > 3.0:
            score -= 0.5
        elif atr_p < 1.5:
            score += 0.5

    return max(0.0, min(10.0, round(score, 2)))


def compute_all(df6mo: pd.DataFrame) -> dict:
    """Return a full risk metrics dict for a company."""
    if df6mo is None or len(df6mo) < 5:
        return {"score": 5.0, "sharpe": None, "sortino": None,
                "max_drawdown": None, "calmar": None, "atr": None, "atr_pct": None}
    close = df6mo["Close"]
    return {
        "score":        score_risk(df6mo),
        "sharpe":       round(sharpe(close), 3),
        "sortino":      round(sortino(close), 3),
        "max_drawdown": round(max_drawdown(close), 4),
        "calmar":       round(calmar(close), 3),
        "atr":          round(atr(df6mo), 4),
        "atr_pct":      round(atr_pct(df6mo), 3),
    }
