"""Output layer — CSV writer, console display, and email body formatter."""

from __future__ import annotations
import csv
import textwrap
from datetime import date
from pathlib import Path
from engine.config import RESULTS_DIR, TOTAL_USD


# ── CSV ────────────────────────────────────────────────────────────────────────

CSV_COLUMNS = [
    "Sector", "Ticker", "Company",
    "Score_Momentum_5d", "Score_Trend_1mo", "Score_Trend_6mo",
    "Score_Volume", "Score_News_KW", "Score_News_LLM",
    "Score_Technical", "Score_RelStrength", "Score_Valuation",
    "Score_Quality", "Score_Risk",
    "Composite_Score",
    "Decision", "Confidence", "Top_Factor", "Risk_Flag",
    "Event_Risk_Flag",
    "Allocation_Pct", "Amount_USD",
    "Rationale",
]


def _safe_rationale(text: str) -> str:
    """Ensure rationale is CSV-safe (quote if it contains commas)."""
    return text.replace("\n", " ").strip()


def write_csv(results: list[dict], cash_usd: float, run_date: date | None = None) -> Path:
    """
    Write portfolio_analysis_{YYYYMMDD}.csv to RESULTS_DIR.
    GO rows first (sorted by composite desc), then NO-GO.
    Returns the path.
    """
    if run_date is None:
        run_date = date.today()

    filename = RESULTS_DIR / f"portfolio_analysis_{run_date.strftime('%Y%m%d')}.csv"
    filename.parent.mkdir(parents=True, exist_ok=True)

    go_rows  = sorted([r for r in results if r.get("decision") == "GO"],
                      key=lambda r: -r.get("composite", 0))
    ngo_rows = sorted([r for r in results if r.get("decision") != "GO"],
                      key=lambda r: -r.get("composite", 0))
    ordered  = go_rows + ngo_rows

    with filename.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, quoting=csv.QUOTE_MINIMAL)
        writer.writerow(CSV_COLUMNS)

        for r in ordered:
            sc = r.get("scores", {})
            conf = r.get("confidence", {})
            writer.writerow([
                r.get("sector", ""),
                r.get("ticker", ""),
                r.get("company", ""),
                sc.get("s1_momentum", ""),
                sc.get("s2_trend_1mo", ""),
                sc.get("s3_trend_6mo", ""),
                sc.get("s4_volume", ""),
                sc.get("s5_news_kw", ""),
                sc.get("s5b_news_llm", ""),
                sc.get("s6_technical", ""),
                sc.get("s7_rel_strength", ""),
                sc.get("s8_valuation", ""),
                sc.get("s9_quality", ""),
                sc.get("s10_risk", ""),
                r.get("composite", ""),
                r.get("decision", ""),
                conf.get("level", "") if isinstance(conf, dict) else "",
                r.get("top_factor", ""),
                r.get("risk_flag", ""),
                "YES" if r.get("event_risk_flag") else "NO",
                r.get("allocation_pct", 0.0) if r.get("decision") == "GO" else 0.0,
                r.get("amount_usd", 0.0)     if r.get("decision") == "GO" else 0.0,
                _safe_rationale(r.get("rationale", "")),
            ])

        # TOTAL row — must be exactly len(CSV_COLUMNS) fields
        total_pct = sum(r.get("allocation_pct", 0.0) for r in go_rows)
        total_amt = sum(r.get("amount_usd", 0.0)     for r in go_rows)
        # Columns: Sector, Ticker, Company, [11 score cols], Composite,
        #          Decision, Confidence, Top_Factor, Risk_Flag, Event_Risk_Flag,
        #          Allocation_Pct, Amount_USD, Rationale
        total_row = (
            ["TOTAL", "-", "-"] +          # 3
            [""] * 12 +                    # 11 score columns + Composite = 12
            ["", "", "", "", ""] +         # Decision, Confidence, Top_Factor, Risk_Flag, Event_Risk_Flag
            [round(total_pct, 2), round(total_amt, 2), ""]  # Allocation_Pct, Amount_USD, Rationale
        )
        assert len(total_row) == len(CSV_COLUMNS), \
            f"TOTAL row has {len(total_row)} fields, expected {len(CSV_COLUMNS)}"
        writer.writerow(total_row)

    return filename


# ── Console output ─────────────────────────────────────────────────────────────

def _bar(value: float, max_val: float = 10.0, width: int = 10) -> str:
    filled = round(value / max_val * width)
    return "█" * filled + "░" * (width - filled)


def print_regime(regime) -> None:
    print(f"\n{'─'*60}")
    print(f"  MARKET REGIME: {regime.regime}   VIX={regime.vix:.1f}   "
          f"SPY {'>' if regime.spy_above_ma200 else '<'} MA200")
    for note in regime.notes:
        print(f"  ⚠  {note}")
    print(f"  Deploy: {regime.allocation_multiplier*100:.0f}% of ${TOTAL_USD:.0f}"
          f"  |  GO threshold: {regime.go_threshold}")
    print(f"{'─'*60}\n")


def print_scores_table(results: list[dict]) -> None:
    go_rows  = sorted([r for r in results if r.get("decision") == "GO"],
                      key=lambda r: -r.get("composite", 0))
    ngo_rows = sorted([r for r in results if r.get("decision") != "GO"],
                      key=lambda r: -r.get("composite", 0))

    header = f"{'Ticker':<6} {'Co':<28} {'Sect':<10} {'S1':>4} {'S2':>4} {'S3':>4} {'S6':>4} {'S7':>4} {'Comp':>5} {'Dec':<7} {'Alloc':>6} {'$':>7}"
    print("\n" + "═"*len(header))
    print(header)
    print("═"*len(header))

    for r in go_rows + ngo_rows:
        sc    = r.get("scores", {})
        alloc = f"{r.get('allocation_pct',0):.1f}%" if r.get("decision") == "GO" else ""
        amt   = f"${r.get('amount_usd',0):.2f}"     if r.get("decision") == "GO" else ""
        conf  = r.get("confidence", {})
        clvl  = conf.get("level", "")[0] if isinstance(conf, dict) and conf.get("level") else " "
        dec_str = f"{'GO':>3} {clvl}" if r.get("decision") == "GO" else "NO-GO"
        print(
            f"{r.get('ticker',''):<6} "
            f"{r.get('company','')[:27]:<28} "
            f"{r.get('sector',''):<10} "
            f"{sc.get('s1_momentum',0):>4.1f} "
            f"{sc.get('s2_trend_1mo',0):>4.1f} "
            f"{sc.get('s3_trend_6mo',0):>4.1f} "
            f"{sc.get('s6_technical',0):>4.1f} "
            f"{sc.get('s7_rel_strength',0):>4.1f} "
            f"{r.get('composite',0):>5.2f} "
            f"{dec_str:<7} "
            f"{alloc:>6} "
            f"{amt:>7}"
        )

    print("═"*len(header))


def print_portfolio_summary(go_items: list[dict], intel: dict, cash_usd: float) -> None:
    print(f"\n{'━'*50}")
    print("  PORTFOLIO SUMMARY")
    print(f"{'━'*50}")
    print(f"  GO positions : {len(go_items)}")
    print(f"  Cash held    : ${cash_usd:.2f}")
    print(f"  Portfolio β  : {intel.get('beta', '—')}")
    print(f"  Risk profile : {intel.get('risk_profile', '')}\n")

    print("  Top holdings:")
    for i, item in enumerate(go_items[:5], 1):
        bar = _bar(item.get("allocation_pct", 0), max_val=15)
        print(f"  {i}. {item['ticker']:<6} {bar} {item['allocation_pct']:.1f}%  ${item['amount_usd']:.2f}")

    print("\n  Sector exposure:")
    for sector, pct in intel.get("sector_exposure", {}).items():
        bar = _bar(pct, max_val=30)
        print(f"  {sector:<12} {bar} {pct:.1f}%")

    worst = intel.get("worst_scenario", {})
    if worst:
        print(f"\n  Worst stress scenario: {worst.get('scenario')}")
        print(f"    Estimated loss: ${worst.get('loss_usd',0):.2f} ({worst.get('loss_pct',0):.1f}%)")
    print(f"{'━'*50}\n")


# ── Email HTML formatter ───────────────────────────────────────────────────────

def format_email_html(
    results: list[dict],
    intel: dict,
    regime,
    cash_usd: float,
    run_date: date | None = None,
) -> str:
    if run_date is None:
        run_date = date.today()

    go_items = sorted(
        [r for r in results if r.get("decision") == "GO"],
        key=lambda r: -r.get("allocation_pct", 0),
    )

    rows_html = ""
    for r in go_items:
        conf  = r.get("confidence", {})
        clvl  = conf.get("level", "—") if isinstance(conf, dict) else "—"
        color = "#1a7a1a" if clvl == "HIGH" else "#7a7a00" if clvl == "MEDIUM" else "#666"
        rows_html += (
            f"<tr>"
            f"<td>{r['ticker']}</td>"
            f"<td>{r['company']}</td>"
            f"<td>{r['sector']}</td>"
            f"<td>{r.get('composite',0):.2f}</td>"
            f"<td style='color:{color}'><b>{clvl}</b></td>"
            f"<td>{r.get('allocation_pct',0):.1f}%</td>"
            f"<td><b>${r.get('amount_usd',0):.2f}</b></td>"
            f"<td style='font-size:11px'>{r.get('rationale','')[:120]}</td>"
            f"</tr>"
        )

    stress_rows = ""
    for s in intel.get("stress", []):
        stress_rows += f"<tr><td>{s['scenario']}</td><td>${s['loss_usd']:.2f}</td><td>{s['loss_pct']:.1f}%</td></tr>"

    html = textwrap.dedent(f"""
    <!DOCTYPE html><html><body style="font-family:Arial,sans-serif;max-width:900px;margin:auto">
    <h2>📊 Portfolio Analysis — {run_date.strftime('%B %d, %Y')}</h2>
    <p><b>Market Regime:</b> {regime.regime} &nbsp;|&nbsp;
       <b>VIX:</b> {regime.vix:.1f} &nbsp;|&nbsp;
       <b>SPY vs MA200:</b> {'Above ✅' if regime.spy_above_ma200 else 'Below ⚠️'}</p>
    <p>{' &nbsp;|&nbsp; '.join(regime.notes)}</p>

    <h3>GO Positions ({len(go_items)} of 39)</h3>
    <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%">
      <tr style="background:#333;color:#fff">
        <th>Ticker</th><th>Company</th><th>Sector</th>
        <th>Score</th><th>Conviction</th>
        <th>Alloc %</th><th>Amount</th><th>Rationale</th>
      </tr>
      {rows_html}
    </table>

    <h3>Portfolio Metrics</h3>
    <p><b>Beta:</b> {intel.get('beta','—')} &nbsp;|&nbsp;
       <b>Cash held:</b> ${cash_usd:.2f} &nbsp;|&nbsp;
       <b>Risk profile:</b> {intel.get('risk_profile','')}</p>

    <h3>Stress Tests</h3>
    <table border="1" cellpadding="5" cellspacing="0" style="border-collapse:collapse">
      <tr style="background:#333;color:#fff">
        <th>Scenario</th><th>Estimated Loss</th><th>Portfolio Impact</th>
      </tr>
      {stress_rows}
    </table>

    <p style="font-size:11px;color:#888;margin-top:20px">
      Generated by quant-engine on {run_date}. Not financial advice.
    </p>
    </body></html>
    """).strip()

    return html
