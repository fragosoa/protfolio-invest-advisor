"""Portfolio-level intelligence — Component #13.

Computes aggregate portfolio metrics and runs simple stress-test scenarios.
"""

from __future__ import annotations
import pandas as pd
from engine import risk_metrics
from engine.config import TOTAL_USD


# Stress scenario shocks (sector → estimated drawdown as positive fraction)
_STRESS_SCENARIOS = {
    "Tech selloff (-20%)":    {"Tech": 0.20, "HArdware": 0.15, "Cloud": 0.12},
    "Energy collapse (-30%)": {"Energy": 0.30},
    "China selloff (-20%)":   {"China": 0.20},
    "Recession shock (-15%)": {s: 0.15 for s in ["Tech", "Cloud", "HArdware", "Energy", "China", "Metals"]},
    "Rate spike (+2%)":       {"Tech": 0.12, "Cloud": 0.10, "Metals": 0.08},
}


def portfolio_beta(go_items: list[dict]) -> float:
    """
    Weighted average beta of the portfolio.
    go_items must have 'beta' and 'allocation_pct' keys.
    """
    total_w = sum(i.get("allocation_pct", 0.0) for i in go_items)
    if total_w <= 0:
        return 1.0
    return round(
        sum(i.get("beta", 1.0) * i.get("allocation_pct", 0.0) for i in go_items) / total_w,
        3,
    )


def portfolio_volatility(go_items: list[dict]) -> float | None:
    """
    Approximate annualised portfolio volatility via weighted ATR %.
    """
    vals = [
        (i.get("allocation_pct", 0.0) / 100, i.get("atr_pct"))
        for i in go_items
        if i.get("atr_pct") is not None
    ]
    if not vals:
        return None
    weighted_atr = sum(w * a for w, a in vals)
    # Convert daily ATR% to annualised vol estimate (rough)
    ann_vol = weighted_atr * (252 ** 0.5)
    return round(ann_vol, 2)


def stress_test(go_items: list[dict], total_usd: float = TOTAL_USD) -> list[dict]:
    """
    Simulate impact of each stress scenario on the portfolio.
    Returns a list of {scenario, loss_usd, loss_pct} dicts.
    """
    results = []
    for scenario_name, shocks in _STRESS_SCENARIOS.items():
        loss = 0.0
        for item in go_items:
            sector  = item.get("sector", "")
            amt_usd = item.get("amount_usd", 0.0)
            shock   = shocks.get(sector, 0.0)
            loss   += amt_usd * shock
        results.append({
            "scenario": scenario_name,
            "loss_usd": round(loss, 2),
            "loss_pct": round(loss / total_usd * 100, 2),
        })
    results.sort(key=lambda r: -r["loss_usd"])
    return results


def sector_exposure(go_items: list[dict]) -> dict[str, float]:
    """Return {sector: total_allocation_pct} for GO positions."""
    exp: dict[str, float] = {}
    for i in go_items:
        s = i.get("sector", "Unknown")
        exp[s] = round(exp.get(s, 0.0) + i.get("allocation_pct", 0.0), 2)
    return dict(sorted(exp.items(), key=lambda x: -x[1]))


def compute_all(go_items: list[dict], total_usd: float = TOTAL_USD) -> dict:
    beta    = portfolio_beta(go_items)
    vol     = portfolio_volatility(go_items)
    stress  = stress_test(go_items, total_usd)
    sectors = sector_exposure(go_items)

    # Risk profile blurb
    if beta > 1.3:
        risk_profile = "Aggressive — high-beta portfolio; amplified drawdowns in sell-offs."
    elif beta > 1.1:
        risk_profile = "Moderately aggressive — above-market beta with growth tilt."
    elif beta > 0.85:
        risk_profile = "Balanced — market-correlated with diversified sector mix."
    else:
        risk_profile = "Defensive — below-market beta; lower upside but reduced drawdown risk."

    worst = stress[0] if stress else {}

    return {
        "beta":          beta,
        "volatility":    vol,
        "stress":        stress,
        "sector_exposure": sectors,
        "risk_profile":  risk_profile,
        "worst_scenario": worst,
    }
