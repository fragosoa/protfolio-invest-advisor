"""Confidence & signal agreement scoring — Component #14.

Measures how many independent signals agree on a bullish direction,
producing a HIGH / MEDIUM / LOW conviction label for each GO position.
"""

from __future__ import annotations
from engine.regime import RegimeState


def compute(
    scores: dict[str, float],
    decision: str,
    regime: RegimeState,
    tech_detail: dict | None = None,
    kw_detail: dict | None = None,
) -> dict:
    """
    Returns a confidence dict with:
        level: "HIGH" | "MEDIUM" | "LOW"
        score: 0.0–1.0
        agreeing: list of agreeing signal names
        conflicting: list of conflicting signal names
    """
    if decision != "GO":
        return {"level": "N/A", "score": 0.0, "agreeing": [], "conflicting": []}

    signals: dict[str, bool] = {}

    # Momentum positive
    signals["short_momentum"]  = scores.get("s1_momentum", 5.0) >= 6.0
    # 1mo trend positive
    signals["1mo_trend"]       = scores.get("s2_trend_1mo", 5.0) >= 6.0
    # 6mo structural trend positive
    signals["6mo_trend"]       = scores.get("s3_trend_6mo", 5.0) >= 6.0
    # Volume healthy
    signals["volume"]          = scores.get("s4_volume", 5.0) >= 5.5
    # News positive
    signals["news_sentiment"]  = scores.get("s5_news_kw", 5.0) >= 6.0
    # Technical structure bullish
    signals["technical"]       = scores.get("s6_technical", 5.0) >= 6.0
    # Outperforming market
    signals["rel_strength"]    = scores.get("s7_rel_strength", 5.0) >= 5.5
    # Valuation not extreme
    signals["valuation"]       = scores.get("s8_valuation", 5.0) >= 4.5
    # Quality fundamentals
    signals["quality"]         = scores.get("s9_quality", 5.0) >= 5.0
    # Risk-adjusted acceptable
    signals["risk"]            = scores.get("s10_risk", 5.0) >= 4.0
    # Regime is supportive
    signals["regime"]          = regime.regime in ("BULL", "NEUTRAL")

    # Extra signals from detail dicts
    if tech_detail:
        signals["macd_bullish"]  = bool(tech_detail.get("macd_bullish", False))
        signals["no_breakout_against"] = not bool(tech_detail.get("near_resistance", False))

    if kw_detail:
        signals["no_divergence"] = not bool(kw_detail.get("divergence", False))
        signals["no_material_neg"] = not bool(kw_detail.get("material_negative", False))

    agreeing    = [k for k, v in signals.items() if v]
    conflicting = [k for k, v in signals.items() if not v]
    score       = len(agreeing) / len(signals) if signals else 0.0

    if score > 0.75:
        level = "HIGH"
    elif score > 0.50:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "level":       level,
        "score":       round(score, 3),
        "agreeing":    agreeing,
        "conflicting": conflicting,
    }
