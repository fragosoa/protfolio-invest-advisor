"""
Quantitative portfolio analysis for 39 companies across 6 sectors.
Scores each company on momentum, trend, volume and news sentiment,
applies GO/NO-GO rules, and builds a $200 allocated portfolio.
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

# ─── CONFIG ───────────────────────────────────────────────────────────────────
RESULTS_DIR   = Path("results")
TODAY         = datetime.now().strftime("%Y%m%d")
TOTAL_USD     = 200.0
SECTOR_CAP    = 0.30   # 30 % of portfolio
COMPANY_CAP   = 0.15   # 15 % of portfolio
COMPANY_MIN   = 4.0    # $4  absolute minimum

COMPANIES = {
    "China": [
        ("Tencent", "TCEHY"), ("Alibaba Group", "BABA"), ("JD.com", "JD"),
        ("Baidu", "BIDU"), ("PDD Holdings", "PDD"),
    ],
    "Cloud": [
        ("Microsoft", "MSFT"), ("Alphabet", "GOOGL"), ("Amazon", "AMZN"),
        ("Meta Platforms", "META"), ("Oracle", "ORCL"), ("Salesforce", "CRM"),
        ("Adobe", "ADBE"), ("Palantir Technologies", "PLTR"),
        ("ServiceNow", "NOW"), ("Snowflake", "SNOW"),
    ],
    "Energy": [
        ("Exxon Mobil", "XOM"), ("Chevron", "CVX"), ("ConocoPhillips", "COP"),
        ("Schlumberger", "SLB"), ("Occidental Petroleum", "OXY"),
    ],
    "HArdware": [
        ("Apple", "AAPL"), ("Tesla", "TSLA"), ("Netflix", "NFLX"),
        ("Cisco Systems", "CSCO"), ("Arista Networks", "ANET"),
    ],
    "Metals": [
        ("Newmont", "NEM"), ("Barrick Gold", "GOLD"), ("Franco-Nevada", "FNV"),
        ("Wheaton Precious Metals", "WPM"),
    ],
    "Tech": [
        ("NVIDIA", "NVDA"), ("Advanced Micro Devices", "AMD"),
        ("Broadcom", "AVGO"),
        ("Taiwan Semiconductor Manufacturing Company", "TSM"),
        ("ASML Holding", "ASML"), ("Qualcomm", "QCOM"), ("Intel", "INTC"),
        ("Micron Technology", "MU"), ("Super Micro Computer", "SMCI"),
        ("Arm Holdings", "ARM"),
    ],
}

# ─── PATH HELPERS ─────────────────────────────────────────────────────────────
def _safe(s: str) -> str:
    return "".join(c if c.isalnum() or c in " _-" else "_" for c in s).strip().replace(" ", "_")

def company_dir(sector: str, company: str, ticker: str) -> Path:
    return RESULTS_DIR / sector / f"{_safe(company)}_{ticker}"

# ─── DATA LOADING ─────────────────────────────────────────────────────────────
def load_csv(path: Path) -> pd.DataFrame:
    try:
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
        df = df[cols].apply(pd.to_numeric, errors="coerce").dropna(subset=["Open", "Close"])
        return df
    except Exception:
        return pd.DataFrame()

def load_news(sector: str, company: str, ticker: str) -> list[dict]:
    d = company_dir(sector, company, ticker)
    files = sorted(d.glob(f"{ticker}_news_*.json"))
    if not files:
        return []
    try:
        return json.loads(files[-1].read_text())
    except Exception:
        return []

# ─── METRIC PRIMITIVES ────────────────────────────────────────────────────────
def pct_chg(df: pd.DataFrame) -> float:
    if len(df) < 2:
        return 0.0
    return float((df["Close"].iloc[-1] / df["Close"].iloc[0] - 1) * 100)

def above_ma(df: pd.DataFrame, w: int) -> bool | None:
    if len(df) < w:
        return None
    val = df["Close"].rolling(w).mean().iloc[-1]
    return bool(df["Close"].iloc[-1] > val)

def ma_slope(df: pd.DataFrame, w: int, look: int = 5) -> str:
    if len(df) < w + look:
        return "flat"
    ma = df["Close"].rolling(w).mean().dropna()
    if len(ma) < look:
        return "flat"
    delta = ma.iloc[-1] - ma.iloc[-look]
    thr   = ma.iloc[-1] * 0.002        # 0.2 % threshold
    if delta >  thr: return "rising"
    if delta < -thr: return "falling"
    return "flat"

def vol_ratio(df: pd.DataFrame) -> float:
    """Average volume on up-days / average volume on down-days."""
    if len(df) < 5:
        return 1.0
    df = df.copy()
    df["up"] = df["Close"] > df["Open"]
    up_v = df.loc[ df["up"], "Volume"].mean()
    dn_v = df.loc[~df["up"], "Volume"].mean()
    if pd.isna(dn_v) or dn_v == 0: return 2.0
    if pd.isna(up_v):               return 0.5
    return float(up_v / dn_v)

# ─── SCORING FUNCTIONS ────────────────────────────────────────────────────────
def score_momentum(df5d: pd.DataFrame, df1wk: pd.DataFrame) -> float:
    """S1 — short-term momentum (5d + 1wk). Scale 0-10."""
    s = 5.0

    c5 = pct_chg(df5d)
    if   c5 >  5: s += 2.0
    elif c5 >  3: s += 1.5
    elif c5 >  1: s += 0.75
    elif c5 > -1: s += 0.0
    elif c5 > -3: s -= 1.5
    else:         s -= 2.5

    c1 = pct_chg(df1wk)
    if   c1 >  3: s += 1.5
    elif c1 >  1: s += 0.75
    elif c1 > -1: s += 0.0
    elif c1 > -3: s -= 0.75
    else:         s -= 1.5

    vr = vol_ratio(df5d)
    if   vr > 1.5: s += 0.75
    elif vr > 1.0: s += 0.25
    elif vr < 0.7: s -= 0.75

    if len(df1wk) >= 3:
        up = int((df1wk["Close"] > df1wk["Open"]).sum())
        if up >= 4: s += 0.5
        elif up <= 1: s -= 0.5

    return round(min(10.0, max(0.0, s)), 2)


def score_trend_1mo(df1mo: pd.DataFrame) -> float:
    """S2 — medium-term trend (1mo). Scale 0-10."""
    s = 5.0

    c = pct_chg(df1mo)
    if   c >  10: s += 2.5
    elif c >   5: s += 1.5
    elif c >   2: s += 0.75
    elif c >  -2: s += 0.0
    elif c >  -5: s -= 1.0
    elif c > -10: s -= 2.0
    else:         s -= 3.0

    for w, pts in [(5, 1.0), (10, 1.0)]:
        above = above_ma(df1mo, w)
        if   above is True:  s += pts
        elif above is False: s -= pts

    for w in [5, 10]:
        sl = ma_slope(df1mo, w)
        if   sl == "rising":  s += 0.5
        elif sl == "falling": s -= 0.5

    return round(min(10.0, max(0.0, s)), 2)


def score_trend_6mo(df6mo: pd.DataFrame) -> float:
    """S3 — macro / structural trend (6mo). Scale 0-10."""
    s = 5.0

    c = pct_chg(df6mo)
    if   c >  30: s += 3.0
    elif c >  15: s += 2.0
    elif c >   5: s += 1.0
    elif c >  -5: s += 0.0
    elif c > -15: s -= 1.5
    elif c > -30: s -= 2.5
    else:         s -= 3.5

    for w, pts in [(10, 1.0), (30, 1.0)]:
        above = above_ma(df6mo, w)
        if   above is True:  s += pts
        elif above is False: s -= pts

    for w in [10, 30]:
        sl = ma_slope(df6mo, w)
        if   sl == "rising":  s += 0.5
        elif sl == "falling": s -= 0.5

    # Golden / death cross signal
    if len(df6mo) >= 35:
        ma10 = df6mo["Close"].rolling(10).mean()
        ma30 = df6mo["Close"].rolling(30).mean()
        if (ma10.iloc[-1] > ma30.iloc[-1]) and (ma10.iloc[-6] <= ma30.iloc[-6]):
            s += 1.0   # recent golden cross
        elif (ma10.iloc[-1] < ma30.iloc[-1]) and (ma10.iloc[-6] >= ma30.iloc[-6]):
            s -= 1.0   # recent death cross

    return round(min(10.0, max(0.0, s)), 2)


def score_volume(df5d: pd.DataFrame, df1mo: pd.DataFrame, df6mo: pd.DataFrame) -> float:
    """S4 — volume conviction across periods. Scale 0-10."""
    pts = []
    for df in [df5d, df1mo, df6mo]:
        if len(df) >= 5:
            vr = vol_ratio(df)
            if   vr > 2.0: pts.append(9.0)
            elif vr > 1.5: pts.append(8.0)
            elif vr > 1.2: pts.append(7.0)
            elif vr > 1.0: pts.append(6.0)
            elif vr > 0.8: pts.append(4.5)
            elif vr > 0.6: pts.append(3.0)
            else:           pts.append(1.5)
    return round(float(np.mean(pts)) if pts else 5.0, 2)


# ─── NEWS SENTIMENT ───────────────────────────────────────────────────────────
_POS = [
    "beat", "beats", "exceeded", "surpassed", "raised guidance", "upgrade",
    "upgraded", "outperform", "record revenue", "record earnings", "strong demand",
    "growth", "buy rating", "strong buy", "momentum", "profit", "partnership",
    "launch", "expanded", "accelerat", "rally", "dividend", "buyback",
]
_NEG = [
    "miss", "missed", "below expectations", "cut guidance", "lowered guidance",
    "downgrade", "downgraded", "underperform", "decline", "fell short", "loss",
    "investigation", "lawsuit", "fraud", "resign", "warning",
    "weak demand", "slowdown", "ban", "sanction", "layoff",
]
_MATERIAL_NEG = [
    "fraud", "sec investigation", "trading halt", "earnings miss",
    "guidance cut", "ceo resign", "executive resign",
]

def score_news(articles: list[dict], ticker: str, company: str) -> tuple[float, bool, str]:
    """Returns (score 0-10, material_negative, tone_label)."""
    if not articles:
        return 5.0, False, "no news data"

    pos = neg = neu = 0
    mat_neg = False
    co_word = company.lower().split()[0]

    for a in articles:
        text = (a.get("title", "") + " " + a.get("summary", "")).lower()
        relevant = ticker.lower() in text or co_word in text

        p = sum(1 for w in _POS if w in text)
        n = sum(1 for w in _NEG if w in text)

        if relevant:
            for mn in _MATERIAL_NEG:
                if mn in text:
                    mat_neg = True

        if p > n: pos += 1
        elif n > p: neg += 1
        else: neu += 1

    total  = len(articles)
    pos_r  = pos / total
    neg_r  = neg / total

    if mat_neg:
        return 2.0, True, f"material negative event ({pos}P/{neg}N of {total})"
    if pos_r >= 0.60: sc, tone = 8.0, f"strong positive bias ({pos}/{total})"
    elif pos_r >= 0.40: sc, tone = 7.0, f"positive bias ({pos}/{total})"
    elif pos_r >= 0.25: sc, tone = 6.0, f"slight positive tilt ({pos}/{total})"
    elif neg_r >= 0.60: sc, tone = 2.5, f"strong negative bias ({neg}/{total})"
    elif neg_r >= 0.40: sc, tone = 3.5, f"negative bias ({neg}/{total})"
    elif neg_r >= 0.25: sc, tone = 4.5, f"slight negative tilt ({neg}/{total})"
    else:               sc, tone = 5.5, f"mixed/neutral ({pos}P {neu}Nu {neg}N)"

    return round(sc, 2), False, tone


# ─── AUTO NO-GO ───────────────────────────────────────────────────────────────
def check_auto_nogo(df6mo: pd.DataFrame, mat_neg: bool) -> tuple[bool, str]:
    if mat_neg:
        return True, "Material negative news event flags significant downside risk"
    if len(df6mo) >= 30:
        if above_ma(df6mo, 30) is False and ma_slope(df6mo, 30) == "falling":
            return True, "Price below falling MA30 confirming structural downtrend"
    return False, ""


# ─── RATIONALE ────────────────────────────────────────────────────────────────
def build_rationale(d: dict, decision: str) -> str:
    """One sentence, ≤20 words, no commas."""
    if d["auto_nogo"]:
        return d["nogo_reason"]

    composite = d["composite"]
    s1, s2, s3, s5 = d["s1"], d["s2"], d["s3"], d["s5"]

    if decision == "NO-GO":
        if composite < 5.0:
            worst = min([("momentum", s1), ("monthly trend", s2), ("macro trend", s3)],
                        key=lambda x: x[1])
            return f"Score {composite} below 5.0 — weakest dimension is {worst[0]} at {worst[1]}"
        return "Sector already holds two higher-scoring GO positions"

    # GO
    if composite >= 7.0:
        leaders = sorted([("momentum", s1), ("monthly trend", s2),
                          ("macro trend", s3), ("news sentiment", s5)],
                         key=lambda x: x[1], reverse=True)
        top = leaders[0][0]
        return f"High-conviction GO driven by {top} with multi-period technical alignment"
    return f"Conditional GO — composite {composite} with sector capacity available"


# ─── ALLOCATION ───────────────────────────────────────────────────────────────
def allocate(go_items: list[dict]) -> dict[str, dict]:
    """Returns {ticker: {pct, usd}} for GO companies after all caps applied."""
    if not go_items:
        return {}

    items = [dict(i) for i in go_items]
    ts = sum(i["composite"] for i in items)
    for i in items:
        i["w"] = i["composite"] / ts

    # Iteratively enforce sector cap then company cap
    for _ in range(100):
        changed = False

        # Sector cap
        sec = {}
        for i in items:
            sec[i["sector"]] = sec.get(i["sector"], 0.0) + i["w"]
        for s, sw in sec.items():
            if sw > SECTOR_CAP + 1e-9:
                f = SECTOR_CAP / sw
                for i in items:
                    if i["sector"] == s:
                        i["w"] *= f
                changed = True

        tw = sum(i["w"] for i in items)
        for i in items: i["w"] /= tw

        # Company cap
        for i in items:
            if i["w"] > COMPANY_CAP + 1e-9:
                excess = i["w"] - COMPANY_CAP
                i["w"] = COMPANY_CAP
                others = [x for x in items if x is not i]
                ow = sum(x["w"] for x in others)
                if ow > 0:
                    for x in others:
                        x["w"] += excess * x["w"] / ow
                changed = True

        tw = sum(i["w"] for i in items)
        for i in items: i["w"] /= tw

        if not changed:
            break

    # Apply $4 floor — remove violators and recurse once
    result = {}
    for i in items:
        pct = i["w"] * 100
        usd = pct / 100 * TOTAL_USD
        result[i["ticker"]] = {"pct": pct, "usd": usd, "drop": usd < COMPANY_MIN}

    dropped = [i for i in items if result[i["ticker"]]["drop"]]
    if dropped:
        remaining = [i for i in items if not result[i["ticker"]]["drop"]]
        for d in dropped:
            result[d["ticker"]] = {"pct": 0.0, "usd": 0.0, "drop": True}
        if remaining:
            tr = sum(i["w"] for i in remaining)
            for i in remaining: i["w"] /= tr
            sub = allocate(remaining)      # recursive re-run without dropped items
            for ticker, v in sub.items():
                result[ticker] = v

    # Round to 2 dp; top GO absorbs rounding residual
    active = [i for i in items if not result[i["ticker"]].get("drop", True)
              and result[i["ticker"]]["pct"] > 0]
    if active:
        for i in active:
            result[i["ticker"]]["pct"] = round(result[i["ticker"]]["pct"], 2)
            result[i["ticker"]]["usd"] = round(result[i["ticker"]]["pct"] / 100 * TOTAL_USD, 2)
        total_pct = sum(result[i["ticker"]]["pct"] for i in active)
        diff = round(100.0 - total_pct, 2)
        if abs(diff) >= 0.01:
            top = sorted(active, key=lambda x: -result[x["ticker"]]["pct"])[0]
            result[top["ticker"]]["pct"] = round(result[top["ticker"]]["pct"] + diff, 2)
            result[top["ticker"]]["usd"] = round(
                result[top["ticker"]]["pct"] / 100 * TOTAL_USD, 2)

    return result


# ─── MAIN ─────────────────────────────────────────────────────────────────────
def main() -> None:
    print("=" * 72)
    print(f"  PORTFOLIO ANALYSIS  |  {len(sum(COMPANIES.values(), []))} companies  |  6 sectors")
    print("=" * 72)

    # ── PASS 1: compute scores and flags ──────────────────────────────────────
    all_data: list[dict] = []
    for sector, companies in COMPANIES.items():
        for company, ticker in companies:
            d = company_dir(sector, company, ticker)
            df5d  = load_csv(d / f"{ticker}_5d.csv")
            df1wk = load_csv(d / f"{ticker}_1wk.csv")
            df1mo = load_csv(d / f"{ticker}_1mo.csv")
            df6mo = load_csv(d / f"{ticker}_6mo.csv")
            news  = load_news(sector, company, ticker)

            s1 = score_momentum(df5d, df1wk)
            s2 = score_trend_1mo(df1mo)
            s3 = score_trend_6mo(df6mo)
            s4 = score_volume(df5d, df1mo, df6mo)
            s5, mat_neg, news_tone = score_news(news, ticker, company)

            composite = round(s1*0.25 + s2*0.25 + s3*0.25 + s4*0.10 + s5*0.15, 2)

            auto_nogo, nogo_reason = check_auto_nogo(df6mo, mat_neg)

            all_data.append({
                "sector": sector, "ticker": ticker, "company": company,
                "s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5,
                "composite": composite,
                "auto_nogo": auto_nogo, "nogo_reason": nogo_reason,
                "news_tone": news_tone,
                # store key stats for diagnostics
                "chg_5d":  round(pct_chg(df5d), 2),
                "chg_1mo": round(pct_chg(df1mo), 2),
                "chg_6mo": round(pct_chg(df6mo), 2),
            })

    # ── PASS 2: GO / NO-GO decisions (sector-aware) ──────────────────────────
    sector_go_counts = {s: 0 for s in COMPANIES}

    # Step A — auto GO (score ≥ 7.0, no auto no-go)
    for d in all_data:
        if not d["auto_nogo"] and d["composite"] >= 7.0:
            d["decision"] = "GO"
            sector_go_counts[d["sector"]] += 1
        else:
            d["decision"] = None

    # Step B — auto NO-GO
    for d in all_data:
        if d["decision"] is None and d["auto_nogo"]:
            d["decision"] = "NO-GO"

    # Step C — conditional (5.0–6.9), highest score first within sector
    for sector in COMPANIES:
        pending = sorted(
            [d for d in all_data if d["sector"] == sector and d["decision"] is None],
            key=lambda x: x["composite"], reverse=True,
        )
        for d in pending:
            if d["composite"] >= 5.0:
                if sector_go_counts[d["sector"]] < 2:
                    d["decision"] = "GO"
                    sector_go_counts[d["sector"]] += 1
                else:
                    d["decision"] = "NO-GO"
            else:
                d["decision"] = "NO-GO"

    # Catch any stragglers
    for d in all_data:
        if d["decision"] is None:
            d["decision"] = "NO-GO"

    # Attach rationales
    for d in all_data:
        d["rationale"] = build_rationale(d, d["decision"])

    # ── PASS 3: allocation ────────────────────────────────────────────────────
    go_records = [d for d in all_data if d["decision"] == "GO"]
    alloc      = allocate(go_records)

    # Resolve companies that fell below $4 floor after allocation
    for d in all_data:
        if d["decision"] == "GO":
            info = alloc.get(d["ticker"], {})
            if info.get("drop", False) or info.get("pct", 0) == 0.0:
                d["decision"] = "NO-GO"
                d["rationale"] = "Allocation below $4 minimum after cap enforcement"

    # ── BUILD OUTPUT ROWS ─────────────────────────────────────────────────────
    rows = []
    for d in all_data:
        ticker = d["ticker"]
        if d["decision"] == "GO":
            info = alloc.get(ticker, {})
            alloc_pct = info.get("pct", 0.0)
            amount    = info.get("usd", 0.0)
        else:
            alloc_pct = 0.0
            amount    = 0.0

        rows.append({
            "Sector":            d["sector"],
            "Ticker":            ticker,
            "Company":           d["company"],
            "Score_Momentum_5d": d["s1"],
            "Score_Trend_1mo":   d["s2"],
            "Score_Trend_6mo":   d["s3"],
            "Score_Volume":      d["s4"],
            "Score_News":        d["s5"],
            "Composite_Score":   d["composite"],
            "Decision":          d["decision"],
            "Rationale":         d["rationale"],
            "Allocation_Pct":    alloc_pct,
            "Amount_USD":        amount,
        })

    # Sort: GO (composite desc) then NO-GO (composite desc)
    go_rows   = sorted([r for r in rows if r["Decision"] == "GO"],
                       key=lambda x: -x["Composite_Score"])
    nogo_rows = sorted([r for r in rows if r["Decision"] != "GO"],
                       key=lambda x: -x["Composite_Score"])
    sorted_rows = go_rows + nogo_rows

    df_out = pd.DataFrame(sorted_rows)

    # TOTAL row
    tot_pct = round(sum(r["Allocation_Pct"] for r in sorted_rows), 2)
    tot_usd = round(sum(r["Amount_USD"]     for r in sorted_rows), 2)
    total_row = {
        "Sector": "TOTAL", "Ticker": "-", "Company": "-",
        "Score_Momentum_5d": "", "Score_Trend_1mo": "", "Score_Trend_6mo": "",
        "Score_Volume": "", "Score_News": "", "Composite_Score": "",
        "Decision": "", "Rationale": "",
        "Allocation_Pct": tot_pct, "Amount_USD": tot_usd,
    }
    df_out = pd.concat([df_out, pd.DataFrame([total_row])], ignore_index=True)

    out_path = RESULTS_DIR / f"portfolio_analysis_{TODAY}.csv"
    df_out.to_csv(out_path, index=False)

    # ── CONSOLE SUMMARY ───────────────────────────────────────────────────────
    go_count   = len(go_rows)
    nogo_count = len(nogo_rows)
    go_sectors = len({r["Sector"] for r in go_rows})

    # Sector allocation totals
    sec_alloc: dict[str, float] = {}
    for r in go_rows:
        sec_alloc[r["Sector"]] = sec_alloc.get(r["Sector"], 0.0) + r["Allocation_Pct"]

    print(f"\n{'─'*72}")
    print(f"  SCORING DETAIL  (sorted by Composite Score descending)")
    print(f"{'─'*72}")
    print(f"  {'Ticker':<6}  {'Sector':<10}  {'S1':>5}  {'S2':>5}  {'S3':>5}  "
          f"{'S4':>5}  {'S5':>5}  {'COMP':>6}  {'Decision':<8}  {'6mo%':>6}")
    print(f"  {'─'*6}  {'─'*10}  {'─'*5}  {'─'*5}  {'─'*5}  "
          f"{'─'*5}  {'─'*5}  {'─'*6}  {'─'*8}  {'─'*6}")
    for d in sorted(all_data, key=lambda x: -x["composite"]):
        print(f"  {d['ticker']:<6}  {d['sector']:<10}  {d['s1']:>5.2f}  "
              f"{d['s2']:>5.2f}  {d['s3']:>5.2f}  {d['s4']:>5.2f}  "
              f"{d['s5']:>5.2f}  {d['composite']:>6.2f}  "
              f"{d['decision']:<8}  {d['chg_6mo']:>+6.1f}%")

    print(f"\n{'─'*72}")
    print(f"  PORTFOLIO ALLOCATION  (${TOTAL_USD:.0f} total)")
    print(f"{'─'*72}")
    print(f"  {'Ticker':<6}  {'Company':<42}  {'Pct':>6}  {'USD':>7}")
    print(f"  {'─'*6}  {'─'*42}  {'─'*6}  {'─'*7}")
    for r in go_rows:
        print(f"  {r['Ticker']:<6}  {r['Company']:<42}  "
              f"{r['Allocation_Pct']:>5.2f}%  ${r['Amount_USD']:>6.2f}")
    print(f"  {'─'*60}")
    print(f"  {'TOTAL':<50}  {tot_pct:>5.2f}%  ${tot_usd:>6.2f}")

    print(f"\n{'─'*72}")
    print(f"  PORTFOLIO SUMMARY")
    print(f"{'─'*72}")
    print(f"  GO positions  : {go_count}")
    print(f"  NO-GO         : {nogo_count}")
    print(f"  Sectors in GO : {go_sectors}")

    print(f"\n  Top 3 holdings:")
    for r in go_rows[:3]:
        print(f"    {r['Ticker']:<6}  {r['Allocation_Pct']:>5.2f}%  ${r['Amount_USD']:>6.2f}  "
              f"({r['Sector']})")

    capped = [s for s, p in sec_alloc.items() if p >= 29.5]
    if capped:
        print(f"\n  Sectors at 30% cap: {', '.join(capped)}")
    else:
        print(f"\n  No sector reached the 30% cap")

    print(f"\n  Sector breakdown:")
    for s, pct in sorted(sec_alloc.items(), key=lambda x: -x[1]):
        bar = "█" * int(pct / 2)
        print(f"    {s:<12}  {pct:>5.2f}%  {bar}")

    high_conv = [r for r in go_rows if r["Composite_Score"] >= 7.0]
    n_sectors = go_sectors
    print(f"\n  Risk profile: {go_count} positions across {n_sectors} sectors; "
          f"{len(high_conv)} high-conviction (≥7.0) names; "
          f"diversified across growth technology and defensive cyclicals "
          f"with hard sector and position caps enforced.")

    print(f"\n  CSV written → {out_path}\n")


if __name__ == "__main__":
    main()
