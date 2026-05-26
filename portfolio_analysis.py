"""Portfolio analysis — main orchestrator.

Run:  python portfolio_analysis.py

Pipeline:
  1. Detect market regime (SPY / VIX / DXY)
  2. For each company: load CSV + news + fundamentals, run 10-dimension scoring
  3. Build correlation matrix for GO candidates
  4. Apply GO/NO-GO decisions (regime-adjusted thresholds)
  5. Allocate $200 with sector/company/ATR caps + event-risk reductions
  6. Compute confidence, explainability, portfolio intelligence
  7. Write CSV + print console report
"""

from __future__ import annotations
import json
from datetime import date
from pathlib import Path

import pandas as pd

from engine.config import RESULTS_DIR, TOTAL_USD, load_companies
from engine import (
    regime       as regime_mod,
    scoring      as scoring_mod,
    decision     as decision_mod,
    allocation   as alloc_mod,
    confidence   as conf_mod,
    explainability as expl_mod,
    portfolio_intel as intel_mod,
    correlation  as corr_mod,
    fundamentals as fund_mod,
    sizing,
    event_risk   as event_mod,
)
from engine.output import (
    write_csv, print_regime, print_scores_table, print_portfolio_summary,
    format_email_html,
)


def safe_name(s: str) -> str:
    return "".join(c if c.isalnum() or c in " _-" else "_" for c in s).strip().replace(" ", "_")


# ── Data loaders ───────────────────────────────────────────────────────────────

def _load_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        return df.dropna(subset=["Close"])
    except Exception:
        return None


def _load_news(folder: Path, ticker: str) -> list[dict]:
    news_files = sorted(folder.glob(f"{ticker}_news_*.json"))
    if not news_files:
        return []
    try:
        with news_files[-1].open() as f:
            return json.load(f)
    except Exception:
        return []


def _load_fundamentals(folder: Path) -> dict:
    path = folder / "fundamentals.json"
    if not path.exists():
        return {}
    try:
        with path.open() as f:
            return json.load(f)
    except Exception:
        return {}


def _company_folder(sector: str, company: str, ticker: str) -> Path:
    return RESULTS_DIR / sector / f"{safe_name(company)}_{ticker}"


# ── Per-company analysis ───────────────────────────────────────────────────────

def analyse_company(ticker: str, company: str, sector: str) -> dict:
    folder = _company_folder(sector, company, ticker)

    df5d  = _load_csv(folder / f"{ticker}_5d.csv")
    df1wk = _load_csv(folder / f"{ticker}_1wk.csv")
    df1mo = _load_csv(folder / f"{ticker}_1mo.csv")
    df6mo = _load_csv(folder / f"{ticker}_6mo.csv")

    articles  = _load_news(folder, ticker)
    fund_info = _load_fundamentals(folder)
    if not fund_info:
        fund_info = fund_mod.fetch_fundamentals(ticker, sector, company, use_cache=False)

    score_result = scoring_mod.compute_all(
        df5d, df1wk, df1mo, df6mo,
        articles, ticker, fund_info,
    )

    ev_risk = event_mod.check(ticker)
    sz      = sizing.compute_all(df6mo)
    beta    = corr_mod.beta_vs_spy(df6mo["Close"]) \
              if df6mo is not None and len(df6mo) > 10 else 1.0

    return {
        "ticker":            ticker,
        "company":           company,
        "sector":            sector,
        "composite":         score_result["composite"],
        "scores":            score_result["scores"],
        "material_negative": score_result["material_negative"],
        "kw_detail":         score_result["kw_detail"],
        "llm_detail":        score_result["llm_detail"],
        "tech_detail":       score_result["tech_detail"],
        "rs_detail":         score_result["rs_detail"],
        "event_risk":        ev_risk,
        "event_risk_flag":   ev_risk.get("event_risk_flag", False),
        "atr_max_size_pct":  sz.get("atr_max_size_pct"),
        "atr_pct":           sz.get("atr_pct"),
        "beta":              beta,
        "df6mo":             df6mo,
        "fund_info":         fund_info,
    }


# ── Correlation matrix ────────────────────────────────────────────────────────

def build_corr_matrix(all_results: list[dict]) -> pd.DataFrame:
    price_map: dict[str, pd.Series] = {}
    for r in all_results:
        df = r.get("df6mo")
        if df is not None and len(df) > 20:
            price_map[r["ticker"]] = df["Close"]
    if not price_map:
        return pd.DataFrame()
    price_df = corr_mod.build_price_matrix(price_map)
    return corr_mod.correlation_matrix(price_df)


# ── Main pipeline ──────────────────────────────────────────────────────────────

def main(notify: bool = False) -> Path:
    run_date = date.today()
    sectors  = load_companies()

    print("\n" + "█" * 60)
    print("  QUANTITATIVE PORTFOLIO ENGINE")
    print(f"  Run date: {run_date}")
    print("█" * 60)

    # 1. Market regime
    print("\n[1/6] Detecting market regime…")
    regime = regime_mod.detect_regime()
    print_regime(regime)

    # 2. Analyse all 39 companies
    print("[2/6] Analysing all companies…")
    all_results: list[dict] = []
    total = sum(len(v) for v in sectors.values())
    idx = 0
    for sector, companies in sectors.items():
        for info in companies:
            idx += 1
            ticker  = info["ticker"]
            company = info["name"]
            print(f"  [{idx:>2}/{total}] {ticker:<6} {company}")
            result = analyse_company(ticker, company, sector)
            all_results.append(result)

    # 3. Correlation matrix
    print("\n[3/6] Building correlation matrix…")
    corr_matrix = build_corr_matrix(all_results)

    # 4. GO/NO-GO decisions
    print("[4/6] Applying GO/NO-GO decisions…")
    decided = decision_mod.run(all_results, regime)

    go_items  = [r for r in decided if r.get("decision") == "GO"]
    ngo_items = [r for r in decided if r.get("decision") != "GO"]

    # Correlation penalties
    if not corr_matrix.empty and go_items:
        go_items = corr_mod.apply_correlation_penalties(go_items, corr_matrix)

    # 5. Allocation
    print("[5/6] Allocating portfolio…")
    allocated_go, cash_usd = alloc_mod.allocate(go_items, regime, TOTAL_USD)

    # Merge GO + NO-GO into final list
    allocated_tickers = {i["ticker"] for i in allocated_go}
    final_results = list(allocated_go)
    for r in ngo_items:
        final_results.append(r)
    # Re-add GOs dropped by $4 floor (already marked NO-GO in allocation.py)
    for r in go_items:
        if r["ticker"] not in allocated_tickers and r not in final_results:
            final_results.append(r)

    # 6. Confidence, explainability, portfolio intelligence
    print("[6/6] Computing intelligence layers…")
    for item in final_results:
        item["confidence"] = conf_mod.compute(
            item.get("scores", {}),
            item.get("decision", "NO-GO"),
            regime,
            item.get("tech_detail"),
            item.get("kw_detail"),
        )
        expl_mod.annotate(item, regime.regime)

    final_go = [r for r in final_results if r.get("decision") == "GO"]
    intel    = intel_mod.compute_all(final_go, TOTAL_USD)

    # Remove large DataFrames before output
    for r in final_results:
        r.pop("df6mo", None)
        r.pop("fund_info", None)

    # Console report
    print_scores_table(final_results)
    print_portfolio_summary(final_go, intel, cash_usd)

    # Write CSV
    csv_path = write_csv(final_results, cash_usd, run_date)
    print(f"\n  CSV: {csv_path}")

    # Write portfolio intelligence JSON
    intel_path = RESULTS_DIR / f"portfolio_intel_{run_date.strftime('%Y%m%d')}.json"
    intel_path.write_text(json.dumps({
        "date":            str(run_date),
        "regime":          regime.regime,
        "vix":             regime.vix,
        "spy_above_ma200": regime.spy_above_ma200,
        "regime_notes":    regime.notes,
        "beta":            intel.get("beta"),
        "volatility":      intel.get("volatility"),
        "risk_profile":    intel.get("risk_profile"),
        "sector_exposure": intel.get("sector_exposure", {}),
        "stress":          intel.get("stress", []),
        "cash_usd":        cash_usd,
    }, indent=2))
    print(f"  Intel: {intel_path}")

    # Optional email
    if notify:
        html = format_email_html(final_results, intel, regime, cash_usd, run_date)
        from notifier.email_sender import send_analysis
        send_analysis(html, csv_path, run_date.strftime("%Y-%m-%d"))

    return csv_path


if __name__ == "__main__":
    main()
