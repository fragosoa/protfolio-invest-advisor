"""Volatility & position sizing engine — Component #5.

Computes ATR-based max position size and a partial Kelly Criterion estimate.
These feed into allocation.py as an additional per-position cap.
"""

from __future__ import annotations
import math
from engine.config import TOTAL_USD, RISK_PER_TRADE_PCT, ATR_STOP_MULTIPLE
from engine import risk_metrics


def atr_max_size(df6mo, total_usd: float = TOTAL_USD) -> float:
    """
    Maximum position size (as fraction of portfolio) implied by 1 % risk
    per trade with a 2-ATR stop loss.

    Returns a fraction (e.g. 0.12 = 12 % max).
    Returns 0.15 (default company cap) when ATR data is unavailable.
    """
    a = risk_metrics.atr(df6mo)
    last_close = float(df6mo["Close"].iloc[-1]) if df6mo is not None and len(df6mo) else 0.0

    if math.isnan(a) or a <= 0 or last_close <= 0:
        return 0.15

    risk_dollars = total_usd * RISK_PER_TRADE_PCT
    stop_dollars = a * ATR_STOP_MULTIPLE
    shares       = risk_dollars / stop_dollars
    position_val = shares * last_close
    fraction     = position_val / total_usd

    # Hard cap: never let ATR formula exceed 25 %
    return min(0.25, max(0.02, round(fraction, 4)))


def half_kelly(win_rate: float, avg_win: float, avg_loss: float) -> float:
    """
    Half-Kelly fraction.

    win_rate  — probability of a winning trade (0–1)
    avg_win   — average gain per winning trade (fraction, e.g. 0.08)
    avg_loss  — average loss per losing trade  (fraction, positive, e.g. 0.04)

    Returns a fraction to size the position. Capped at 0.20.
    """
    if avg_win <= 0 or avg_loss <= 0:
        return 0.05
    full_kelly = (win_rate * avg_win - (1 - win_rate) * avg_loss) / avg_win
    half = full_kelly / 2
    return min(0.20, max(0.02, round(half, 4)))


def estimate_kelly_from_scores(scores: list[float]) -> float:
    """
    Estimate half-Kelly from a list of composite scores.

    Heuristic: scores ≥ 7.0 are treated as wins, below as losses.
    Average win/loss assumed from historical return distributions.
    """
    if not scores:
        return 0.05
    wins    = [s for s in scores if s >= 7.0]
    losses  = [s for s in scores if s < 7.0]
    win_rate = len(wins) / len(scores)
    # Map score to estimated return: score 8 ~ 8 % gain, score 4 ~ 4 % loss
    avg_win  = (sum(wins)   / len(wins)  / 100) if wins   else 0.08
    avg_loss = (sum(losses) / len(losses) / 100) if losses else 0.04
    return half_kelly(win_rate, avg_win, avg_loss)


def compute_all(df6mo, total_usd: float = TOTAL_USD) -> dict:
    return {
        "atr_max_size_pct": round(atr_max_size(df6mo, total_usd) * 100, 2),
        "atr":              round(risk_metrics.atr(df6mo), 4) if df6mo is not None else None,
        "atr_pct":          round(risk_metrics.atr_pct(df6mo), 3) if df6mo is not None else None,
    }
