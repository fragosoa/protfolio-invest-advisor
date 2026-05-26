"""Valuation + Fundamental Quality layers — Components #2 and #9.

Fetches ticker.info from yfinance and caches it as fundamentals.json
alongside the price data. Computes valuation score (S8) and quality score (S9).
"""

from __future__ import annotations
import json
import math
from pathlib import Path
import yfinance as yf
from engine.config import RESULTS_DIR


# Fields we care about (subset of the ~200 fields in yf.info)
_VALUATION_FIELDS = [
    "forwardPE", "trailingPE", "trailingPegRatio", "enterpriseToEbitda",
    "priceToSalesTrailing12Months", "freeCashflow", "marketCap",
    "revenueGrowth", "earningsGrowth", "grossMargins", "operatingMargins",
]
_QUALITY_FIELDS = [
    "returnOnEquity", "returnOnAssets", "debtToEquity",
    "currentRatio", "quickRatio", "freeCashflow",
    "earningsGrowth", "revenueGrowth",
]


def _cache_path(sector: str, company: str, ticker: str) -> Path:
    from engine.config import RESULTS_DIR
    safe = "".join(c if c.isalnum() or c in " _-" else "" for c in company).replace(" ", "_")
    return RESULTS_DIR / sector / f"{safe}_{ticker}" / "fundamentals.json"


def fetch_fundamentals(ticker: str, sector: str, company: str, use_cache: bool = True) -> dict:
    """Load fundamentals from cache or yfinance."""
    path = _cache_path(sector, company, ticker)
    if use_cache and path.exists():
        try:
            with path.open() as f:
                return json.load(f)
        except Exception:
            pass

    try:
        info = yf.Ticker(ticker).info or {}
        subset = {k: info.get(k) for k in set(_VALUATION_FIELDS + _QUALITY_FIELDS)}
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as f:
            json.dump(subset, f, indent=2)
        return subset
    except Exception:
        return {}


def _safe(info: dict, key: str) -> float | None:
    v = info.get(key)
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


# ── Valuation score S8 (0–10) ─────────────────────────────────────────────────

def score_valuation(info: dict) -> float:
    """Penalise expensive valuations, reward reasonable ones."""
    score = 5.0

    fpe = _safe(info, "forwardPE")
    peg = _safe(info, "trailingPegRatio")
    eveb = _safe(info, "enterpriseToEbitda")
    ps   = _safe(info, "priceToSalesTrailing12Months")
    rev_gr = _safe(info, "revenueGrowth")   # fraction, e.g. 0.12 = 12 %
    fcf    = _safe(info, "freeCashflow")
    mcap   = _safe(info, "marketCap")

    # Forward P/E
    if fpe is not None:
        if fpe < 0:
            score -= 2.0            # negative earnings
        elif fpe < 15:
            score += 1.5            # cheap
        elif fpe < 25:
            score += 0.5
        elif fpe < 40:
            pass                    # fair
        elif fpe < 60:
            score -= 1.0
        else:
            score -= 2.0            # extreme multiple

    # PEG (price/earnings-to-growth)
    if peg is not None and peg > 0:
        if peg < 1.0:
            score += 1.0
        elif peg < 2.0:
            score += 0.5
        elif peg > 3.0:
            score -= 1.0

    # EV/EBITDA
    if eveb is not None:
        if eveb < 10:
            score += 0.5
        elif eveb > 40:
            score -= 0.5

    # Price/Sales — penalise extreme PS (common in high-growth names)
    if ps is not None:
        if ps < 2:
            score += 0.5
        elif ps > 20:
            score -= 0.5

    # FCF yield bonus (positive FCF relative to market cap)
    if fcf is not None and mcap and mcap > 0:
        fcf_yield = fcf / mcap
        if fcf_yield > 0.05:
            score += 1.0
        elif fcf_yield > 0.02:
            score += 0.5
        elif fcf_yield < 0:
            score -= 1.0

    # Revenue growth modifier (fast-growers can justify higher multiples)
    if rev_gr is not None:
        if rev_gr > 0.30:
            score += 0.5    # high growth offsets rich valuation
        elif rev_gr < -0.05:
            score -= 0.5    # declining revenue → worse any valuation

    return max(0.0, min(10.0, round(score, 2)))


# ── Fundamental quality score S9 (0–10) ──────────────────────────────────────

def score_quality(info: dict) -> float:
    """Reward ROIC, ROE, healthy balance sheet."""
    score = 5.0

    roe  = _safe(info, "returnOnEquity")    # fraction
    roa  = _safe(info, "returnOnAssets")
    d2e  = _safe(info, "debtToEquity")
    cr   = _safe(info, "currentRatio")
    eg   = _safe(info, "earningsGrowth")
    gm   = _safe(info, "grossMargins")
    om   = _safe(info, "operatingMargins")

    # ROE
    if roe is not None:
        if roe > 0.30:
            score += 1.5
        elif roe > 0.15:
            score += 0.75
        elif roe < 0:
            score -= 1.5
        elif roe < 0.05:
            score -= 0.5

    # ROA
    if roa is not None:
        if roa > 0.15:
            score += 0.5
        elif roa < 0:
            score -= 0.5

    # Debt/Equity
    if d2e is not None:
        if d2e < 0.5:
            score += 0.5
        elif d2e > 2.0:
            score -= 1.0
        elif d2e > 3.0:
            score -= 1.5

    # Current ratio
    if cr is not None:
        if cr >= 2.0:
            score += 0.5
        elif cr < 1.0:
            score -= 0.5

    # Earnings growth
    if eg is not None:
        if eg > 0.25:
            score += 0.5
        elif eg < -0.15:
            score -= 0.5

    # Operating margin
    if om is not None:
        if om > 0.25:
            score += 0.5
        elif om < 0:
            score -= 1.0

    return max(0.0, min(10.0, round(score, 2)))


def compute_all(info: dict) -> dict:
    return {
        "score_valuation": score_valuation(info),
        "score_quality":   score_quality(info),
        "forwardPE":       _safe(info, "forwardPE"),
        "peg":             _safe(info, "trailingPegRatio"),
        "ev_ebitda":       _safe(info, "enterpriseToEbitda"),
        "price_sales":     _safe(info, "priceToSalesTrailing12Months"),
        "roe":             _safe(info, "returnOnEquity"),
        "debt_equity":     _safe(info, "debtToEquity"),
        "current_ratio":   _safe(info, "currentRatio"),
        "gross_margin":    _safe(info, "grossMargins"),
        "operating_margin":_safe(info, "operatingMargins"),
        "revenue_growth":  _safe(info, "revenueGrowth"),
        "earnings_growth": _safe(info, "earningsGrowth"),
    }
