"""Explainability layer — Component #15.

Generates human-readable rationales, factor contribution analysis,
and per-decision explanations for every company in the portfolio.
"""

from __future__ import annotations
from engine.config import SCORE_WEIGHTS

_DIM_LABELS = {
    "s1_momentum":     "short-term momentum",
    "s2_trend_1mo":    "1-month trend",
    "s3_trend_6mo":    "6-month macro trend",
    "s4_volume":       "volume conviction",
    "s5_news_kw":      "news sentiment",
    "s5b_news_llm":    "news sentiment (LLM)",
    "s6_technical":    "technical structure",
    "s7_rel_strength": "relative strength vs market",
    "s8_valuation":    "valuation",
    "s9_quality":      "fundamental quality",
    "s10_risk":        "risk-adjusted metrics",
}


def top_factor(scores: dict[str, float]) -> str:
    """Return the dimension name with the highest weighted contribution."""
    weighted = {k: scores.get(k, 5.0) * SCORE_WEIGHTS.get(k, 0) for k in SCORE_WEIGHTS}
    return _DIM_LABELS.get(max(weighted, key=weighted.get), "unknown")


def risk_flag(scores: dict[str, float]) -> str:
    """Return the dimension name with the lowest score (biggest drag)."""
    return _DIM_LABELS.get(min(scores, key=lambda k: scores.get(k, 10.0)), "unknown")


def factor_contributions(scores: dict[str, float]) -> list[dict]:
    """Return sorted list of {dimension, score, weight, contribution}."""
    rows = []
    for key, weight in SCORE_WEIGHTS.items():
        sc = scores.get(key, 5.0)
        rows.append({
            "dimension":    _DIM_LABELS.get(key, key),
            "score":        round(sc, 2),
            "weight":       weight,
            "contribution": round(sc * weight, 4),
        })
    rows.sort(key=lambda r: -r["contribution"])
    return rows


def build_rationale(
    ticker: str,
    decision: str,
    composite: float,
    scores: dict[str, float],
    decision_reason: str,
    kw_detail: dict | None = None,
    tech_detail: dict | None = None,
    rs_detail: dict | None = None,
    event_risk: dict | None = None,
) -> str:
    """
    Generate a concise 1–2 sentence rationale.

    Avoids commas in the first sentence to keep CSV-safe (quotes added by output.py if needed).
    """
    if decision == "GO":
        tf = top_factor(scores)
        s_momentum = scores.get("s1_momentum", 5.0)
        s_trend    = scores.get("s3_trend_6mo", 5.0)
        s_news     = scores.get("s5_news_kw", 5.0)

        parts: list[str] = []

        # Lead with the strongest driver
        if s_trend >= 8.0:
            parts.append(f"strong 6-month structural uptrend (score {s_trend:.1f})")
        elif s_momentum >= 7.5:
            parts.append(f"strong short-term momentum (score {s_momentum:.1f})")

        if s_news >= 7.5:
            narr = kw_detail.get("narratives", []) if kw_detail else []
            if narr:
                parts.append(f"positive narrative: {narr[0]}")
            else:
                parts.append("positive news sentiment")

        if tech_detail and tech_detail.get("breakout"):
            parts.append("confirmed volume breakout")
        if tech_detail and tech_detail.get("macd_bullish"):
            parts.append("MACD bullish crossover")

        if rs_detail and rs_detail.get("rs_spy", 0) > 10:
            parts.append(f"outperforming SPY by {rs_detail['rs_spy']:.1f}%")

        if event_risk and event_risk.get("flags"):
            parts.append(f"NOTE: {event_risk['flags'][0]}")

        body = " | ".join(parts) if parts else f"composite {composite:.2f} qualifies under {tf}"
        return f"GO — composite {composite:.2f}: {body}"

    else:
        # NO-GO rationale
        reason = decision_reason
        if "material negative" in reason:
            mat = kw_detail.get("material_neg_hits", []) if kw_detail else []
            hit = mat[0] if mat else "negative event"
            return f"NO-GO — material negative event: {hit}"
        if "MA30" in reason or "downtrend" in reason:
            return f"NO-GO — 6mo structural downtrend: price below falling MA30"
        if "sector" in reason and "GOs" in reason:
            return f"NO-GO — sector cap reached; score {composite:.2f} did not qualify"
        if "floor" in reason:
            return f"NO-GO — composite {composite:.2f} below minimum threshold"
        return f"NO-GO — {reason[:80]}"


def annotate(item: dict, regime_name: str) -> dict:
    """
    Add explainability fields to a company result dict.
    Modifies in-place and returns the same dict.
    """
    scores  = item.get("scores", {})
    item["top_factor"] = top_factor(scores)
    item["risk_flag"]  = risk_flag(scores)
    item["factor_contributions"] = factor_contributions(scores)
    item["rationale"] = build_rationale(
        ticker          = item.get("ticker", ""),
        decision        = item.get("decision", "NO-GO"),
        composite       = item.get("composite", 0.0),
        scores          = scores,
        decision_reason = item.get("decision_reason", ""),
        kw_detail       = item.get("kw_detail"),
        tech_detail     = item.get("tech_detail"),
        rs_detail       = item.get("rs_detail"),
        event_risk      = item.get("event_risk"),
    )
    return item
