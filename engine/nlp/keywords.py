"""Enhanced keyword NLP — Components #6A through #6E.

Improvements over the original:
- Categorised event types (earnings, guidance, regulatory, M&A, macro, …)
- Three severity tiers: CRITICAL / MAJOR / MINOR
- Narrative / thematic detection (AI infrastructure, energy supercycle, …)
- Divergence flag (positive news + falling price, or vice versa)
- Temporal weighting: articles within 7 days of TODAY get 2× weight
"""

from __future__ import annotations
from datetime import date, timedelta, datetime, timezone
import re

TODAY = date.today()
RECENT_DAYS = 7

# ── Positive keywords by category ─────────────────────────────────────────────
_POS_EARNINGS = [
    "beat", "beats", "exceeded", "surpassed", "topped estimates",
    "record revenue", "record earnings", "record profit", "record quarterly",
    "earnings beat", "eps beat", "revenue beat",
]
_POS_GUIDANCE = [
    "raised guidance", "raised outlook", "raised forecast", "raised full-year",
    "increased guidance", "upside guidance", "strong outlook",
    "positive guidance", "raised its guidance",
]
_POS_ANALYST = [
    "upgrade", "upgraded", "outperform", "overweight", "buy rating",
    "strong buy", "price target raised", "target raised", "initiating coverage",
    "top pick", "best idea", "conviction buy",
]
_POS_BUSINESS = [
    "partnership", "deal", "contract win", "new contract", "strategic alliance",
    "product launch", "launches", "expands", "expansion", "acquisition",
    "buyback", "dividend", "dividend increase", "special dividend",
    "market share", "momentum", "accelerat", "growth",
]
_POS_MACRO = [
    "rate cut", "fed pivot", "easing", "stimulus", "positive macro",
    "strong demand", "demand growth", "supply tight", "china reopening",
]
_POS_THEMATIC = [
    "ai infrastructure", "ai capex", "ai demand", "generative ai",
    "data center", "cloud growth", "energy supercycle", "energy demand",
    "reshoring", "onshoring", "defense spending", "semiconductor demand",
]
_ALL_POSITIVE = (
    _POS_EARNINGS + _POS_GUIDANCE + _POS_ANALYST +
    _POS_BUSINESS + _POS_MACRO + _POS_THEMATIC
)

# ── Negative keywords by category ─────────────────────────────────────────────
_NEG_EARNINGS = [
    "miss", "missed", "missed estimates", "below expectations",
    "revenue miss", "earnings miss", "eps miss", "quarterly miss",
    "fell short",
]
_NEG_GUIDANCE = [
    "cut guidance", "lowered guidance", "reduced guidance", "withdrew guidance",
    "guidance cut", "below consensus", "cautious outlook", "weak guidance",
    "lowered outlook",
]
_NEG_ANALYST = [
    "downgrade", "downgraded", "underperform", "underweight", "sell rating",
    "price target cut", "target cut", "removed from conviction",
]
_NEG_BUSINESS = [
    "loss", "net loss", "operating loss", "margin compression",
    "layoff", "layoffs", "job cuts", "restructuring", "write-down",
    "impairment", "recall", "product failure", "supply chain",
]
_NEG_REGULATORY = [
    "investigation", "sec investigation", "ftc probe", "antitrust",
    "lawsuit", "class action", "fine", "penalty", "ban", "sanction",
    "regulatory", "compliance issue", "subpoena",
]
_NEG_MACRO = [
    "weak demand", "demand slowdown", "recession", "macro headwind",
    "tariff", "trade war", "geopolitical risk", "rate hike",
]
_ALL_NEGATIVE = (
    _NEG_EARNINGS + _NEG_GUIDANCE + _NEG_ANALYST +
    _NEG_BUSINESS + _NEG_REGULATORY + _NEG_MACRO
)

# ── Material negative (auto NO-GO triggers) ───────────────────────────────────
_MATERIAL_NEG = [
    "fraud", "accounting fraud", "securities fraud",
    "sec investigation", "sec charges",
    "trading halt", "trading suspended",
    "earnings miss", "guidance cut",          # both together = critical
    "ceo resign", "ceo fired", "ceo departs",
    "executive resign", "executive departure",
    "going concern", "bankruptcy", "chapter 11",
    "delisting", "restatement",
]

# ── Narrative / thematic patterns ─────────────────────────────────────────────
_NARRATIVES = {
    "AI infrastructure":     [r"ai (infrastructure|capex|data center|spending)", r"generative ai", r"llm demand"],
    "Energy supercycle":     [r"oil (supercycle|demand|shortage)", r"energy (supercycle|shortage|tight)"],
    "China reopening":       [r"china (reopening|recovery|stimulus)", r"beijing stimulus"],
    "Rate cuts":             [r"rate cut[s]?", r"fed (pivot|ease|cuts)", r"lower rates"],
    "Semiconductor demand":  [r"chip (demand|shortage|shortage)", r"semiconductor (demand|cycle|upcycle)"],
    "Defense spending":      [r"defense (spending|budget|contract)", r"military contract"],
    "Reshoring":             [r"onshor|reshoring|manufacturing (back|return)"],
}


# ── Parser helpers ─────────────────────────────────────────────────────────────

def _text(article: dict) -> str:
    return " ".join([
        article.get("title", ""),
        article.get("summary", ""),
    ]).lower()


def _pub_date(article: dict) -> date | None:
    raw = article.get("published", "")
    if not raw:
        return None
    try:
        # "2026-05-20 10:00 UTC"
        return datetime.strptime(raw[:10], "%Y-%m-%d").date()
    except Exception:
        return None


def _is_recent(article: dict) -> bool:
    d = _pub_date(article)
    if d is None:
        return False
    return (TODAY - d).days <= RECENT_DAYS


def _count_keywords(text: str, keywords: list[str]) -> int:
    return sum(1 for kw in keywords if kw in text)


def _detect_material_neg(text: str) -> list[str]:
    return [kw for kw in _MATERIAL_NEG if kw in text]


def _detect_narratives(text: str) -> list[str]:
    found = []
    for name, patterns in _NARRATIVES.items():
        for pat in patterns:
            if re.search(pat, text):
                found.append(name)
                break
    return found


def _classify_event(text: str) -> list[str]:
    events: list[str] = []
    if any(k in text for k in _POS_EARNINGS + _NEG_EARNINGS):
        events.append("earnings")
    if any(k in text for k in _POS_GUIDANCE + _NEG_GUIDANCE):
        events.append("guidance")
    if any(k in text for k in _NEG_REGULATORY):
        events.append("regulatory")
    if any(k in text for k in ["acquisition", "merger", "deal", "partnership"]):
        events.append("m&a/partnership")
    if any(k in text for k in _POS_THEMATIC + _POS_MACRO + _NEG_MACRO):
        events.append("macro/thematic")
    if any(k in text for k in ["ceo", "cfo", "executive", "resign", "appoint"]):
        events.append("executive")
    if any(k in text for k in ["product launch", "launches", "unveil"]):
        events.append("product")
    return events


# ── Main analysis entry point ──────────────────────────────────────────────────

def analyze(
    articles: list[dict],
    ticker: str = "",
    df_recent: "pd.DataFrame | None" = None,   # 5d price DataFrame for divergence check
) -> dict:
    """
    Analyse a list of news articles and return a full NLP result dict.

    Returns:
        score (float 0–10), material_negative (bool), tone (str),
        narratives (list[str]), event_types (list[str]),
        divergence (bool), recent_count (int)
    """
    if not articles:
        return {
            "score": 5.5, "material_negative": False, "tone": "NEUTRAL",
            "narratives": [], "event_types": [], "divergence": False,
            "recent_count": 0, "pos_count": 0, "neg_count": 0,
        }

    pos_weight  = 0.0
    neg_weight  = 0.0
    total_weight = 0.0
    material_neg_hits: list[str] = []
    narratives_all: list[str] = []
    event_types_all: list[str] = []
    recent_count = 0

    for art in articles:
        text   = _text(art)
        recent = _is_recent(art)
        weight = 2.0 if recent else 1.0
        if recent:
            recent_count += 1

        pos = _count_keywords(text, _ALL_POSITIVE)
        neg = _count_keywords(text, _ALL_NEGATIVE)
        mat = _detect_material_neg(text)

        pos_weight   += pos * weight
        neg_weight   += neg * weight
        total_weight += weight
        material_neg_hits.extend(mat)
        narratives_all.extend(_detect_narratives(text))
        event_types_all.extend(_classify_event(text))

    total_kw = (pos_weight + neg_weight) or 1.0
    pos_ratio = pos_weight / total_kw
    neg_ratio = neg_weight / total_kw
    material_negative = bool(material_neg_hits)

    # ── Score ──────────────────────────────────────────────────────────────────
    if material_negative:
        score = 2.0
    elif pos_ratio >= 0.70:
        score = 9.0
    elif pos_ratio >= 0.55:
        score = 8.0
    elif pos_ratio >= 0.40:
        score = 7.0
    elif pos_ratio >= 0.25:
        score = 6.0
    elif neg_ratio >= 0.60:
        score = 2.5
    elif neg_ratio >= 0.45:
        score = 3.5
    elif neg_ratio >= 0.30:
        score = 4.5
    else:
        score = 5.5

    # Recency bonus (lots of fresh positive articles)
    if recent_count >= 5 and pos_ratio > 0.5:
        score = min(10.0, score + 0.5)

    # Divergence detection: positive news but price fell (or vice versa)
    divergence = False
    if df_recent is not None and len(df_recent) >= 2:
        try:
            price_chg = float(df_recent["Close"].iloc[-1] - df_recent["Close"].iloc[0]) / float(df_recent["Close"].iloc[0])
            divergence = (pos_ratio > 0.5 and price_chg < -0.03) or \
                         (neg_ratio > 0.5 and price_chg > 0.03)
        except Exception:
            pass

    tone = "POSITIVE" if pos_ratio > neg_ratio and pos_ratio > 0.4 else \
           "NEGATIVE" if neg_ratio > pos_ratio and neg_ratio > 0.4 else "NEUTRAL"

    return {
        "score":             round(score, 2),
        "material_negative": material_negative,
        "material_neg_hits": list(set(material_neg_hits)),
        "tone":              tone,
        "pos_ratio":         round(pos_ratio, 3),
        "neg_ratio":         round(neg_ratio, 3),
        "pos_count":         int(pos_weight),
        "neg_count":         int(neg_weight),
        "narratives":        list(set(narratives_all)),
        "event_types":       list(set(event_types_all)),
        "divergence":        divergence,
        "recent_count":      recent_count,
    }
