"""Daily runner — fetch fresh data, run analysis, send email.

Run:  python run_daily.py

To schedule daily (macOS cron):
    crontab -e
    0 7 * * 1-5 cd /Users/adolfofragoso/Documents/projects/investing && python run_daily.py >> logs/daily.log 2>&1
"""

import sys
from pathlib import Path

# Ensure logs directory exists
(Path(__file__).parent / "logs").mkdir(exist_ok=True)


def main():
    print("=" * 60)
    print("  DAILY PORTFOLIO PIPELINE")
    print("=" * 60)

    # 1. Fetch fresh data
    print("\n[STEP 1] Fetching latest price data, news & fundamentals…")
    try:
        import fetch_data
        fetch_data.main()
        print("  ✓ Data fetch complete")
    except Exception as e:
        print(f"  ✗ Data fetch failed: {e}")
        sys.exit(1)

    # 2. Run portfolio analysis
    print("\n[STEP 2] Running portfolio analysis…")
    try:
        import portfolio_analysis
        csv_path = portfolio_analysis.main(notify=False)  # notify handled below
        print(f"  ✓ Analysis complete: {csv_path}")
    except Exception as e:
        print(f"  ✗ Analysis failed: {e}")
        sys.exit(1)

    # 3. Send email notification
    print("\n[STEP 3] Sending email notification…")
    try:
        from datetime import date
        from engine.config import RESULTS_DIR
        from engine import regime as regime_mod, portfolio_intel as intel_mod
        from engine.output import format_email_html
        from notifier.email_sender import send_analysis, _CONFIGURED

        if not _CONFIGURED:
            print("  ⚠  SMTP not configured — skipping email (see .env.example)")
        else:
            # Re-load results to format email
            import json, csv
            run_date = date.today()
            csv_file = RESULTS_DIR / f"portfolio_analysis_{run_date.strftime('%Y%m%d')}.csv"
            intel_file = RESULTS_DIR / f"portfolio_intel_{run_date.strftime('%Y%m%d')}.json"

            intel = json.loads(intel_file.read_text()) if intel_file.exists() else {}
            regime = regime_mod.detect_regime()

            # Build minimal results list from CSV for email formatting
            results = []
            with csv_file.open() as f:
                for row in csv.DictReader(f):
                    if row.get("Ticker") in ("-", ""):
                        continue
                    results.append({
                        "ticker":         row["Ticker"],
                        "company":        row["Company"],
                        "sector":         row["Sector"],
                        "composite":      float(row.get("Composite_Score") or 0),
                        "decision":       row["Decision"],
                        "allocation_pct": float(row.get("Allocation_Pct") or 0),
                        "amount_usd":     float(row.get("Amount_USD") or 0),
                        "rationale":      row.get("Rationale", ""),
                        "confidence":     {"level": row.get("Confidence", "")},
                    })

            cash_usd = intel.get("cash_usd", 0.0)
            html = format_email_html(results, intel, regime, cash_usd, run_date)
            send_analysis(html, csv_file, run_date.strftime("%Y-%m-%d"))
    except Exception as e:
        print(f"  ✗ Email failed: {e}")

    print("\n  Pipeline complete.")


if __name__ == "__main__":
    main()
