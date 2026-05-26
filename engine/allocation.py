"""Portfolio construction & allocation engine.

Preserves the original iterative cap-enforcement logic and extends it with:
- ATR-based max position size (from sizing.py)
- Correlation penalty (from correlation.py)
- Regime allocation multiplier (cash position)
- Event-risk reduction factor
"""

from __future__ import annotations
from engine.config import (
    TOTAL_USD, SECTOR_CAP, COMPANY_CAP, COMPANY_MIN,
)
from engine.regime import RegimeState


def allocate(
    go_items: list[dict],
    regime: RegimeState,
    total_usd: float = TOTAL_USD,
) -> tuple[list[dict], float]:
    """
    Build the final portfolio allocation.

    Each item in ``go_items`` must have:
        ticker, company, sector, composite
    And optionally:
        atr_max_size_pct (float, 0–100)
        event_risk reduction_factor (float)
        weight (float) — pre-set by correlation engine

    Returns (allocated_items, cash_usd).
    """
    if not go_items:
        return [], total_usd

    deploy_usd = total_usd * regime.allocation_multiplier

    # ── Step 1: initial weight proportional to composite ──────────────────────
    for item in go_items:
        if "weight" not in item:
            item["weight"] = item["composite"]

    # ── Step 2: apply event-risk reduction to individual weights ──────────────
    for item in go_items:
        rf = item.get("event_risk", {}).get("reduction_factor", 1.0) if item.get("event_risk") else 1.0
        item["weight"] *= rf

    def _total_weight() -> float:
        return sum(i["weight"] for i in go_items)

    def _normalize():
        tw = _total_weight()
        if tw > 0:
            for i in go_items:
                i["weight"] /= tw

    _normalize()

    # ── Step 3: iterative cap enforcement (100 passes) ────────────────────────
    for _ in range(100):
        changed = False

        # Sector cap
        sectors: dict[str, float] = {}
        for i in go_items:
            sectors[i["sector"]] = sectors.get(i["sector"], 0.0) + i["weight"]

        for sector, total_w in sectors.items():
            if total_w > SECTOR_CAP:
                scale = SECTOR_CAP / total_w
                sector_items = [i for i in go_items if i["sector"] == sector]
                for i in sector_items:
                    i["weight"] *= scale
                changed = True

        # Company cap (config + ATR-based)
        for i in go_items:
            atr_cap_pct = i.get("atr_max_size_pct")
            effective_cap = COMPANY_CAP
            if atr_cap_pct is not None:
                effective_cap = min(COMPANY_CAP, atr_cap_pct / 100)
            if i["weight"] > effective_cap:
                i["weight"] = effective_cap
                changed = True

        _normalize()
        if not changed:
            break

    # ── Step 4: drop positions below $COMPANY_MIN ─────────────────────────────
    dropped = True
    while dropped:
        dropped = False
        keep = []
        for i in go_items:
            alloc_usd = i["weight"] * deploy_usd
            if alloc_usd < COMPANY_MIN:
                dropped = True
                i["decision"]        = "NO-GO"
                i["decision_reason"] = f"allocation ${alloc_usd:.2f} below ${COMPANY_MIN} floor after caps"
            else:
                keep.append(i)
        go_items = keep
        if go_items:
            _normalize()

    # ── Step 5: compute final dollar allocations ───────────────────────────────
    for i in go_items:
        i["allocation_pct"] = round(i["weight"] * 100, 2)
        i["amount_usd"]     = round(i["weight"] * deploy_usd, 2)

    # Absorb rounding residual into top position
    if go_items:
        total_allocated = sum(i["amount_usd"] for i in go_items)
        residual = round(deploy_usd - total_allocated, 2)
        go_items[0]["amount_usd"]     = round(go_items[0]["amount_usd"] + residual, 2)
        go_items[0]["allocation_pct"] = round(go_items[0]["amount_usd"] / deploy_usd * 100, 2)

    # Post-rounding sector cap check — trim lowest-ranked in any over-cap sector
    sector_usd: dict[str, float] = {}
    for i in go_items:
        s = i["sector"]
        sector_usd[s] = sector_usd.get(s, 0.0) + i["amount_usd"]
    sector_max = SECTOR_CAP * deploy_usd

    for sector, total_s in sector_usd.items():
        if total_s > sector_max + 0.005:
            excess = round(total_s - sector_max, 2)
            # Deduct from the lowest-ranked (last) company in this sector
            sector_items = [i for i in go_items if i["sector"] == sector]
            if sector_items:
                last = sector_items[-1]
                last["amount_usd"]     = round(last["amount_usd"] - excess, 2)
                last["allocation_pct"] = round(last["amount_usd"] / deploy_usd * 100, 2)

    cash_usd = round(total_usd - deploy_usd, 2)
    return go_items, cash_usd
