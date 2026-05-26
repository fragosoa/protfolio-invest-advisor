"""Market regime detection — Component #1.

Classifies the current macro environment as BULL / NEUTRAL / BEAR using
SPY, QQQ, VIX, 10-year yield, and DXY fetched via yfinance.
"""

from __future__ import annotations
from dataclasses import dataclass, field
import yfinance as yf
import pandas as pd
from engine.config import REGIME_TICKERS, REGIME_ALLOCATION, GO_THRESHOLD


@dataclass
class RegimeState:
    regime: str                     # "BULL" | "NEUTRAL" | "BEAR"
    vix: float
    spy_last: float
    spy_ma50: float
    spy_ma200: float
    qqq_last: float
    qqq_ma50: float
    dxy: float
    tnx: float                      # 10-year yield %
    spy_above_ma200: bool
    spy_above_ma50: bool
    allocation_multiplier: float
    go_threshold: float
    notes: list[str] = field(default_factory=list)


def _fetch_close(ticker: str, period: str = "1y", interval: str = "1d") -> pd.Series:
    try:
        df = yf.Ticker(ticker).history(period=period, interval=interval)
        df.index = df.index.tz_localize(None) if df.index.tzinfo else df.index
        return df["Close"].dropna()
    except Exception:
        return pd.Series(dtype=float)


def _ma(series: pd.Series, window: int) -> float:
    if len(series) >= window:
        return float(series.rolling(window).mean().iloc[-1])
    return float("nan")


def detect_regime() -> RegimeState:
    """Fetch market data and classify the current macro regime."""
    spy_close  = _fetch_close(REGIME_TICKERS["spy"])
    qqq_close  = _fetch_close(REGIME_TICKERS["qqq"])
    vix_close  = _fetch_close(REGIME_TICKERS["vix"], period="5d")
    tnx_close  = _fetch_close(REGIME_TICKERS["tnx"], period="5d")
    dxy_close  = _fetch_close(REGIME_TICKERS["dxy"], period="5d")

    spy_last  = float(spy_close.iloc[-1])  if len(spy_close)  else float("nan")
    qqq_last  = float(qqq_close.iloc[-1]) if len(qqq_close) else float("nan")
    vix       = float(vix_close.iloc[-1]) if len(vix_close) else 20.0
    tnx       = float(tnx_close.iloc[-1]) if len(tnx_close) else float("nan")
    dxy       = float(dxy_close.iloc[-1]) if len(dxy_close) else float("nan")

    spy_ma50  = _ma(spy_close, 50)
    spy_ma200 = _ma(spy_close, 200)
    qqq_ma50  = _ma(qqq_close, 50)

    spy_above_ma200 = spy_last > spy_ma200 if not (pd.isna(spy_last) or pd.isna(spy_ma200)) else True
    spy_above_ma50  = spy_last > spy_ma50  if not (pd.isna(spy_last) or pd.isna(spy_ma50))  else True

    notes: list[str] = []

    # ── Regime classification ──────────────────────────────────────────────────
    if not spy_above_ma200 or vix > 30:
        regime = "BEAR"
        if not spy_above_ma200:
            notes.append("SPY below MA200 — structural bear")
        if vix > 30:
            notes.append(f"VIX={vix:.1f} > 30 — elevated fear")
    elif not spy_above_ma50 or (20 <= vix <= 30):
        regime = "NEUTRAL"
        if not spy_above_ma50:
            notes.append("SPY below MA50 — caution")
        if 20 <= vix <= 30:
            notes.append(f"VIX={vix:.1f} in elevated range 20–30")
    else:
        regime = "BULL"
        notes.append(f"SPY above MA50 & MA200, VIX={vix:.1f} < 20")

    # Macro context notes (informational, don't change regime)
    if not pd.isna(tnx):
        if tnx > 5.0:
            notes.append(f"10Y yield={tnx:.2f}% — high rate environment")
        elif tnx < 3.5:
            notes.append(f"10Y yield={tnx:.2f}% — accommodative rates")
    if not pd.isna(dxy):
        if dxy > 105:
            notes.append(f"DXY={dxy:.1f} — strong dollar headwind for EM/China")

    return RegimeState(
        regime=regime,
        vix=vix,
        spy_last=spy_last,
        spy_ma50=spy_ma50,
        spy_ma200=spy_ma200,
        qqq_last=qqq_last,
        qqq_ma50=qqq_ma50,
        dxy=dxy,
        tnx=tnx,
        spy_above_ma200=spy_above_ma200,
        spy_above_ma50=spy_above_ma50,
        allocation_multiplier=REGIME_ALLOCATION[regime],
        go_threshold=GO_THRESHOLD[regime],
        notes=notes,
    )
