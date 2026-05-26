"""Dynamic GO / NO-GO decision engine — Component #16.

Applies regime-adjusted thresholds, auto-veto rules, and sector caps
to classify each company as GO or NO-GO.
"""

from __future__ import annotations
from engine.config import SCORE_WEIGHTS
from engine.regime import RegimeState

CONDITIONAL_FLOOR = 5.0       # minimum composite to even be considered
MAX_GO_PER_SECTOR = 2         # max sector slots before cap kicks in


def _price_below_falling_ma30(df6mo) -> bool:
    """True if 6mo close < MA(30) AND MA(30) is falling (structural bear)."""
    if df6mo is None or len(df6mo) < 35:
        return False
    import pandas as pd
    close = df6mo["Close"]
    ma30  = close.rolling(30).mean()
    last_ma  = float(ma30.iloc[-1])
    prior_ma = float(ma30.iloc[-6]) if len(ma30) >= 6 else last_ma
    price_below = float(close.iloc[-1]) < last_ma
    ma_falling  = last_ma < prior_ma
    return price_below and ma_falling


def check_auto_nogo(
    df6mo,
    material_negative: bool,
    event_risk: dict | None = None,
) -> tuple[bool, str]:
    """
    Returns (is_auto_nogo, reason_string).
    Checked before composite score thresholds.
    """
    if material_negative:
        return True, "material negative event in news"

    if _price_below_falling_ma30(df6mo):
        return True, "price below falling MA30 — structural 6mo downtrend"

    if event_risk and event_risk.get("imminent_earnings") and \
            event_risk.get("earnings_days", 99) < 3:
        return False, ""   # not an auto-veto, just a reduction

    return False, ""


def classify(
    composite: float,
    auto_nogo: bool,
    auto_nogo_reason: str,
    sector: str,
    sector_go_counts: dict[str, int],
    regime: RegimeState,
) -> tuple[str, str]:
    """
    Classify a company as 'GO' or 'NO-GO'.

    Returns (decision, short_reason).
    Modifies sector_go_counts in-place when a GO is assigned.
    """
    go_threshold = regime.go_threshold

    if auto_nogo:
        return "NO-GO", auto_nogo_reason

    if composite < CONDITIONAL_FLOOR:
        return "NO-GO", f"composite {composite:.2f} below floor {CONDITIONAL_FLOOR}"

    sector_count = sector_go_counts.get(sector, 0)

    if composite >= go_threshold:
        sector_go_counts[sector] = sector_count + 1
        return "GO", f"composite {composite:.2f} ≥ {go_threshold} ({regime.regime} threshold)"

    # Conditional band: CONDITIONAL_FLOOR ≤ composite < go_threshold
    if composite >= CONDITIONAL_FLOOR:
        if sector_count < MAX_GO_PER_SECTOR:
            sector_go_counts[sector] = sector_count + 1
            return "GO", f"conditional GO — composite {composite:.2f}; sector has {sector_count} prior GOs"
        return "NO-GO", f"sector {sector} already has {sector_count} GOs; conditional score {composite:.2f} blocked"

    return "NO-GO", f"composite {composite:.2f} below floor {CONDITIONAL_FLOOR}"


def run(
    company_scores: list[dict],
    regime: RegimeState,
) -> list[dict]:
    """
    Apply GO/NO-GO logic to all companies.

    ``company_scores``: list of dicts, each with keys:
        ticker, company, sector, composite, material_negative,
        df6mo (DataFrame), event_risk (dict or None)

    Returns the same list with 'decision' and 'decision_reason' added.
    Conditional GOs are resolved in descending composite order per sector.
    """
    # Sort descending by composite so higher-scored companies get sector slots first
    ordered = sorted(company_scores, key=lambda d: d["composite"], reverse=True)

    sector_go_counts: dict[str, int] = {}

    for item in ordered:
        auto_nogo, auto_reason = check_auto_nogo(
            item.get("df6mo"),
            item.get("material_negative", False),
            item.get("event_risk"),
        )
        decision, reason = classify(
            composite       = item["composite"],
            auto_nogo       = auto_nogo,
            auto_nogo_reason = auto_reason,
            sector          = item["sector"],
            sector_go_counts = sector_go_counts,
            regime          = regime,
        )
        item["decision"]        = decision
        item["decision_reason"] = reason

    return ordered
