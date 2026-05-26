"""Relative strength vs SPY and QQQ — Component #8.

Measures how a ticker performed relative to the broad market over the same
period, and scores it on a 0–10 scale based on its percentile rank.
"""

from __future__ import annotations
import yfinance as yf
import pandas as pd
import numpy as np
from engine.config import REGIME_TICKERS

_CACHE: dict[str, pd.Series] = {}


def _fetch_benchmark(ticker: str) -> pd.Series:
    if ticker in _CACHE:
        return _CACHE[ticker]
    try:
        df = yf.Ticker(ticker).history(period="6mo", interval="1d")
        df.index = df.index.tz_localize(None) if df.index.tzinfo else df.index
        s = df["Close"].dropna()
        _CACHE[ticker] = s
        return s
    except Exception:
        return pd.Series(dtype=float)


def clear_cache() -> None:
    _CACHE.clear()


def pct_change_total(series: pd.Series) -> float:
    if len(series) < 2:
        return 0.0
    return float((series.iloc[-1] - series.iloc[0]) / series.iloc[0] * 100)


def relative_strength(ticker_close: pd.Series) -> dict:
    """
    Computes:
    - rs_spy: ticker 6mo return − SPY 6mo return
    - rs_qqq: ticker 6mo return − QQQ 6mo return
    - rolling 20-bar RS vs SPY (last value)
    - score S7 (0–10)
    """
    spy = _fetch_benchmark(REGIME_TICKERS["spy"])
    qqq = _fetch_benchmark(REGIME_TICKERS["qqq"])

    ticker_ret = pct_change_total(ticker_close)
    spy_ret    = pct_change_total(spy)
    qqq_ret    = pct_change_total(qqq)

    rs_spy = ticker_ret - spy_ret
    rs_qqq = ticker_ret - qqq_ret

    # Rolling 20-bar relative strength vs SPY
    rolling_rs = _rolling_rs(ticker_close, spy)

    score = _score(rs_spy, rs_qqq)

    return {
        "score":       score,
        "ticker_ret":  round(ticker_ret, 2),
        "spy_ret":     round(spy_ret, 2),
        "qqq_ret":     round(qqq_ret, 2),
        "rs_spy":      round(rs_spy, 2),
        "rs_qqq":      round(rs_qqq, 2),
        "rolling_rs":  round(rolling_rs, 2) if not pd.isna(rolling_rs) else None,
    }


def _rolling_rs(close: pd.Series, bench: pd.Series) -> float:
    """20-bar RS ratio (last value): ticker / bench, normalised."""
    if len(close) < 20 or len(bench) < 20:
        return float("nan")
    try:
        aligned = pd.concat([close.rename("t"), bench.rename("b")], axis=1).dropna()
        if len(aligned) < 20:
            return float("nan")
        rs = aligned["t"] / aligned["b"]
        return float(rs.iloc[-1] / rs.iloc[-20] - 1) * 100  # % change in relative ratio
    except Exception:
        return float("nan")


def _score(rs_spy: float, rs_qqq: float) -> float:
    """
    Score based on outperformance vs both benchmarks.
    Thresholds in percentage points:
    """
    avg_rs = (rs_spy + rs_qqq) / 2
    if avg_rs > 20:
        return 10.0
    elif avg_rs > 10:
        return 9.0
    elif avg_rs > 5:
        return 8.0
    elif avg_rs > 2:
        return 7.0
    elif avg_rs > 0:
        return 6.0
    elif avg_rs > -5:
        return 5.0
    elif avg_rs > -10:
        return 4.0
    elif avg_rs > -20:
        return 3.0
    else:
        return 1.5
