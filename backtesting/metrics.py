"""Backtesting performance metrics — Component #19.

Pure functions that compute standard quant performance statistics
from an equity curve and list of period returns.
"""

from __future__ import annotations
import math
import numpy as np

TRADING_PERIODS_PER_YEAR = 252


def cagr(equity_curve: list[float], periods_per_year: int = TRADING_PERIODS_PER_YEAR) -> float:
    """Compound Annual Growth Rate."""
    if len(equity_curve) < 2 or equity_curve[0] <= 0:
        return 0.0
    n = len(equity_curve) - 1
    years = n / periods_per_year
    return float((equity_curve[-1] / equity_curve[0]) ** (1 / years) - 1) if years > 0 else 0.0


def sharpe(period_returns: list[float], risk_free: float = 0.0,
           periods_per_year: int = TRADING_PERIODS_PER_YEAR) -> float:
    """Annualised Sharpe ratio."""
    r = np.array(period_returns)
    if len(r) < 2 or r.std() == 0:
        return 0.0
    excess = r - risk_free / periods_per_year
    return float(excess.mean() / excess.std() * math.sqrt(periods_per_year))


def sortino(period_returns: list[float], risk_free: float = 0.0,
            periods_per_year: int = TRADING_PERIODS_PER_YEAR) -> float:
    """Annualised Sortino ratio."""
    r = np.array(period_returns)
    if len(r) < 2:
        return 0.0
    excess  = r - risk_free / periods_per_year
    down    = excess[excess < 0]
    if len(down) == 0 or down.std() == 0:
        return float("inf")
    return float(excess.mean() / down.std() * math.sqrt(periods_per_year))


def max_drawdown(equity_curve: list[float]) -> float:
    """Maximum peak-to-trough drawdown (positive fraction)."""
    if len(equity_curve) < 2:
        return 0.0
    eq   = np.array(equity_curve)
    peak = np.maximum.accumulate(eq)
    dd   = (eq - peak) / peak
    return float(abs(dd.min()))


def win_rate(trade_returns: list[float]) -> float:
    """Fraction of profitable trades."""
    if not trade_returns:
        return 0.0
    wins = sum(1 for r in trade_returns if r > 0)
    return wins / len(trade_returns)


def profit_factor(trade_returns: list[float]) -> float:
    """Gross profit / gross loss."""
    gross_win  = sum(r for r in trade_returns if r > 0)
    gross_loss = abs(sum(r for r in trade_returns if r < 0))
    return float(gross_win / gross_loss) if gross_loss > 0 else float("inf")


def compute(
    equity_curve:    list[float],
    period_returns:  list[float],
    initial_capital: float,
    trade_returns:   list[float] | None = None,
) -> dict:
    """Compute all metrics and return as a dict."""
    tr = trade_returns or period_returns
    md = max_drawdown(equity_curve)
    _cagr = cagr(equity_curve)

    return {
        "cagr":           round(_cagr, 4),
        "sharpe":         round(sharpe(period_returns), 3),
        "sortino":        round(sortino(period_returns), 3),
        "max_drawdown":   round(md, 4),
        "calmar":         round(_cagr / md, 3) if md > 0 else None,
        "win_rate":       round(win_rate(tr), 3),
        "profit_factor":  round(profit_factor(tr), 3),
        "total_return":   round((equity_curve[-1] / initial_capital - 1), 4) if equity_curve else 0.0,
        "num_periods":    len(period_returns),
    }
