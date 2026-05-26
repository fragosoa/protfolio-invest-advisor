"""Central configuration — all constants, weights, portfolio caps, company registry."""

from __future__ import annotations
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR     = Path(__file__).parent.parent
SECTORS_DIR  = BASE_DIR / "sectors"
RESULTS_DIR  = BASE_DIR / "results"

# ── Portfolio parameters ───────────────────────────────────────────────────────
TOTAL_USD    = 200.0
SECTOR_CAP   = 0.30   # max 30 % per sector
COMPANY_CAP  = 0.15   # max 15 % per company
COMPANY_MIN  = 4.0    # min $4 per GO position (else treated as NO-GO)

# ── Market-regime allocation multipliers ──────────────────────────────────────
REGIME_ALLOCATION = {
    "BULL":    1.00,   # deploy 100 % of TOTAL_USD
    "NEUTRAL": 0.80,   # deploy 80 %,  hold 20 % cash
    "BEAR":    0.60,   # deploy 60 %,  hold 40 % cash
}

# AUTO-GO composite threshold per regime (CONDITIONAL band always starts at 5.0)
GO_THRESHOLD = {
    "BULL":    7.0,
    "NEUTRAL": 7.5,
    "BEAR":    8.0,
}

# ── Composite score weights (must sum to 1.0) ─────────────────────────────────
SCORE_WEIGHTS = {
    "s1_momentum":     0.15,
    "s2_trend_1mo":    0.15,
    "s3_trend_6mo":    0.13,
    "s4_volume":       0.07,
    "s5_news_kw":      0.10,   # keyword NLP
    "s5b_news_llm":    0.05,   # LLM NLP  (falls back to s5 when key missing)
    "s6_technical":    0.10,
    "s7_rel_strength": 0.10,
    "s8_valuation":    0.07,
    "s9_quality":      0.05,
    "s10_risk":        0.03,
}
assert abs(sum(SCORE_WEIGHTS.values()) - 1.0) < 1e-9, "SCORE_WEIGHTS must sum to 1.0"

# ── Technical-indicator parameters ────────────────────────────────────────────
RSI_PERIOD   = 14
MACD_FAST    = 12
MACD_SLOW    = 26
MACD_SIGNAL  = 9
ADX_PERIOD   = 14
ATR_PERIOD   = 14
EMA_SHORT    = 50
EMA_LONG     = 200

# ── Correlation penalty ────────────────────────────────────────────────────────
CORR_PENALTY_THRESHOLD = 0.85   # if two GOs correlate > this → reduce lower-ranked by 30 %

# ── ATR position-sizing parameters ────────────────────────────────────────────
RISK_PER_TRADE_PCT = 0.01   # risk 1 % of portfolio per position
ATR_STOP_MULTIPLE  = 2.0    # stop loss placed 2 × ATR below entry

# ── Event-risk earnings window ─────────────────────────────────────────────────
EARNINGS_REDUCE_DAYS = 7    # flag upcoming earnings within this many days
EARNINGS_REDUCE_PCT  = 0.30 # reduce allocation by 30 % when flagged

# ── Market-regime benchmark tickers ───────────────────────────────────────────
REGIME_TICKERS = {
    "spy": "SPY",
    "qqq": "QQQ",
    "vix": "^VIX",
    "tnx": "^TNX",   # 10-year yield
    "dxy": "DX-Y.NYB",
}

# ── Company registry (loaded dynamically from sectors/*.csv) ──────────────────
import csv as _csv

def load_companies() -> dict[str, list[dict]]:
    """Return {sector: [{name, ticker}, ...]} by reading sectors/*.csv."""
    import pandas as _pd
    sectors: dict[str, list[dict]] = {}
    for f in sorted(SECTORS_DIR.glob("*.csv")):
        sector = f.stem
        try:
            df = _pd.read_csv(f, encoding="latin-1")
            # Expect columns: Empresa (index 0), Ticker (index 1)
            entries = []
            for _, row in df.iterrows():
                name   = str(row.iloc[0]).strip()
                ticker = str(row.iloc[1]).strip()
                # Skip header-like rows or empty
                if not name or not ticker or name.lower() in ("empresa", "company", "nan"):
                    continue
                if ticker.lower() in ("ticker", "symbol", "nan"):
                    continue
                entries.append({"name": name, "ticker": ticker})
            if entries:
                sectors[sector] = entries
        except Exception:
            pass
    return sectors


COMPANIES = load_companies()   # eagerly loaded at import time
ALL_TICKERS = [e["ticker"] for entries in COMPANIES.values() for e in entries]
