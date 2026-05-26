"""10-dimension composite scoring engine.

Replaces the 5-dimension inline scoring from the original portfolio_analysis.py.
Each dimension is computed by its specialist module; this module aggregates them
into a single composite score using weights from config.py.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from engine.config import SCORE_WEIGHTS
from engine import technical, risk_metrics, relative_strength
from engine.nlp import keywords as kw_nlp, openai_nlp


# ── Legacy primitives (preserved from original for S1–S4 continuity) ──────────

def _pct_chg(df: pd.DataFrame) -> float:
    if df is None or len(df) < 2:
        return 0.0
    return float((df["Close"].iloc[-1] - df["Close"].iloc[0]) / df["Close"].iloc[0] * 100)


def _above_ma(df: pd.DataFrame, w: int) -> bool | None:
    if df is None or len(df) < w:
        return None
    ma = df["Close"].rolling(w).mean().iloc[-1]
    return bool(df["Close"].iloc[-1] > ma)


def _ma_slope(df: pd.DataFrame, w: int, look: int = 5) -> str:
    if df is None or len(df) < w + look:
        return "flat"
    ma = df["Close"].rolling(w).mean().dropna()
    if len(ma) < look + 1:
        return "flat"
    chg = (ma.iloc[-1] - ma.iloc[-1 - look]) / ma.iloc[-1 - look] * 100
    if chg > 0.2:
        return "rising"
    if chg < -0.2:
        return "falling"
    return "flat"


def _vol_ratio(df: pd.DataFrame) -> float:
    if df is None or len(df) < 5:
        return 1.0
    r    = df["Close"].diff()
    up_v = df["Volume"].where(r > 0, 0).mean()
    dn_v = df["Volume"].where(r < 0, 0).mean()
    return float(up_v / dn_v) if dn_v > 0 else 1.0


# ── S1 — Short-term momentum (5d + 1wk) ───────────────────────────────────────

def s1_momentum(df5d: pd.DataFrame, df1wk: pd.DataFrame) -> float:
    score = 5.0
    c5 = _pct_chg(df5d)
    if c5 > 5:    score += 2.0
    elif c5 > 3:  score += 1.5
    elif c5 > 1:  score += 0.75
    elif c5 < -5: score -= 2.5
    elif c5 < -3: score -= 1.5

    c1w = _pct_chg(df1wk)
    if c1w > 3:    score += 1.5
    elif c1w > 1:  score += 0.75
    elif c1w < -3: score -= 1.5
    elif c1w < -1: score -= 0.75

    vr = _vol_ratio(df5d)
    if vr > 1.5:  score += 0.75
    elif vr > 1:  score += 0.25
    elif vr < 0.7: score -= 0.75

    if df1wk is not None and len(df1wk) >= 5:
        up_days = int((df1wk["Close"].diff() > 0).sum())
        if up_days >= 4:  score += 0.5
        elif up_days <= 1: score -= 0.5

    return max(0.0, min(10.0, round(score, 2)))


# ── S2 — Medium-term trend (1mo) ──────────────────────────────────────────────

def s2_trend_1mo(df1mo: pd.DataFrame) -> float:
    score = 5.0
    c = _pct_chg(df1mo)
    if c > 10:    score += 2.5
    elif c > 5:   score += 1.5
    elif c > 2:   score += 0.75
    elif c < -10: score -= 3.0
    elif c < -5:  score -= 2.0
    elif c < -2:  score -= 1.0

    for w in (5, 10):
        ab = _above_ma(df1mo, w)
        if ab is True:   score += 1.0
        elif ab is False: score -= 1.0
        sl = _ma_slope(df1mo, w)
        if sl == "rising":  score += 0.5
        elif sl == "falling": score -= 0.5

    return max(0.0, min(10.0, round(score, 2)))


# ── S3 — Macro structural trend (6mo) ─────────────────────────────────────────

def s3_trend_6mo(df6mo: pd.DataFrame) -> float:
    score = 5.0
    c = _pct_chg(df6mo)
    if c > 30:    score += 3.0
    elif c > 15:  score += 2.0
    elif c > 5:   score += 1.0
    elif c < -30: score -= 3.5
    elif c < -15: score -= 2.5
    elif c < -5:  score -= 1.5

    for w in (10, 30):
        ab = _above_ma(df6mo, w)
        if ab is True:    score += 1.0
        elif ab is False: score -= 1.0
        sl = _ma_slope(df6mo, w)
        if sl == "rising":   score += 0.5
        elif sl == "falling": score -= 0.5

    # Golden / death cross (MA10 vs MA30, 6-bar lookback)
    if df6mo is not None and len(df6mo) >= 36:
        ma10 = df6mo["Close"].rolling(10).mean()
        ma30 = df6mo["Close"].rolling(30).mean()
        if (ma10.iloc[-1] > ma30.iloc[-1]) and (ma10.iloc[-6] <= ma30.iloc[-6]):
            score += 1.0   # golden cross
        elif (ma10.iloc[-1] < ma30.iloc[-1]) and (ma10.iloc[-6] >= ma30.iloc[-6]):
            score -= 1.0   # death cross

    return max(0.0, min(10.0, round(score, 2)))


# ── S4 — Volume conviction ─────────────────────────────────────────────────────

def s4_volume(df5d, df1mo, df6mo) -> float:
    def _map(vr: float) -> float:
        if vr > 2.0:   return 9.0
        if vr > 1.5:   return 8.0
        if vr > 1.2:   return 7.0
        if vr > 1.0:   return 6.0
        if vr > 0.8:   return 4.5
        if vr > 0.6:   return 3.0
        return 1.5

    vals = [_map(_vol_ratio(d)) for d in (df5d, df1mo, df6mo) if d is not None and len(d) >= 5]
    return round(float(np.mean(vals)), 2) if vals else 5.0


# ── S5 — News sentiment (keywords) + S5b (LLM) ───────────────────────────────

def s5_news(articles: list[dict], ticker: str, df5d=None) -> tuple[float, dict]:
    """Returns (keyword_score, full_result_dict)."""
    result = kw_nlp.analyze(articles, ticker, df_recent=df5d)
    return result["score"], result


def s5b_news_llm(articles: list[dict], ticker: str) -> tuple[float, dict]:
    """Returns (llm_score, full_result_dict). Falls back to keywords automatically."""
    result = openai_nlp.analyze_news_llm(articles, ticker)
    return result["score"], result


# ── S6 — Technical quality ────────────────────────────────────────────────────

def s6_technical(df6mo: pd.DataFrame) -> tuple[float, dict]:
    result = technical.analyze(df6mo)
    return result["score"], result


# ── S7 — Relative strength vs SPY/QQQ ────────────────────────────────────────

def s7_relative_strength(close6mo: pd.Series) -> tuple[float, dict]:
    result = relative_strength.relative_strength(close6mo)
    return result["score"], result


# ── S8 — Valuation ────────────────────────────────────────────────────────────

def s8_valuation(fundamentals_info: dict) -> float:
    from engine import fundamentals
    return fundamentals.score_valuation(fundamentals_info)


# ── S9 — Fundamental quality ──────────────────────────────────────────────────

def s9_quality(fundamentals_info: dict) -> float:
    from engine import fundamentals
    return fundamentals.score_quality(fundamentals_info)


# ── S10 — Risk-adjusted ───────────────────────────────────────────────────────

def s10_risk(df6mo: pd.DataFrame) -> float:
    return risk_metrics.score_risk(df6mo)


# ── Composite aggregator ──────────────────────────────────────────────────────

def composite(scores: dict[str, float]) -> float:
    """
    Compute weighted composite from a dict of individual scores.
    Keys must match SCORE_WEIGHTS. Missing keys default to 5.0 (neutral).
    """
    total = 0.0
    for key, weight in SCORE_WEIGHTS.items():
        total += scores.get(key, 5.0) * weight
    return round(total, 2)


def compute_all(
    df5d, df1wk, df1mo, df6mo,
    articles: list[dict],
    ticker: str,
    fundamentals_info: dict,
) -> dict:
    """
    Run all 10 scoring functions and return a dict with every dimension score,
    the composite, and supporting detail dicts.
    """
    _s1   = s1_momentum(df5d, df1wk)
    _s2   = s2_trend_1mo(df1mo)
    _s3   = s3_trend_6mo(df6mo)
    _s4   = s4_volume(df5d, df1mo, df6mo)
    _s5,  kw_detail  = s5_news(articles, ticker, df5d)
    _s5b, llm_detail = s5b_news_llm(articles, ticker)
    _s6,  tech_detail = s6_technical(df6mo)
    close6mo          = df6mo["Close"] if df6mo is not None and len(df6mo) > 1 else pd.Series(dtype=float)
    _s7,  rs_detail  = s7_relative_strength(close6mo)
    _s8   = s8_valuation(fundamentals_info)
    _s9   = s9_quality(fundamentals_info)
    _s10  = s10_risk(df6mo)

    scores = {
        "s1_momentum":     _s1,
        "s2_trend_1mo":    _s2,
        "s3_trend_6mo":    _s3,
        "s4_volume":       _s4,
        "s5_news_kw":      _s5,
        "s5b_news_llm":    _s5b,
        "s6_technical":    _s6,
        "s7_rel_strength": _s7,
        "s8_valuation":    _s8,
        "s9_quality":      _s9,
        "s10_risk":        _s10,
    }

    # Material-negative flag from NLP
    material_negative = kw_detail.get("material_negative", False) or \
                        llm_detail.get("material_negative", False)

    return {
        "scores":           scores,
        "composite":        composite(scores),
        "material_negative": material_negative,
        "kw_detail":        kw_detail,
        "llm_detail":       llm_detail,
        "tech_detail":      tech_detail,
        "rs_detail":        rs_detail,
    }
