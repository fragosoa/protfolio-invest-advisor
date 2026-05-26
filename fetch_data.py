"""Data fetcher — replaces fetch_aapl.py.

Downloads OHLCV price data, candlestick charts, news articles, and
fundamental data for all 39 companies defined in sectors/*.csv.

Run:  python fetch_data.py
"""

import json
import pandas as pd
import yfinance as yf
import mplfinance as mpf
from datetime import datetime
from pathlib import Path

from engine.config import SECTORS_DIR, RESULTS_DIR, COMPANIES, load_companies

NEWS_COUNT = 20

PERIODS = {
    "5d":  {"period": "5d",  "interval": "1h",  "mav": (10, 20)},
    "1wk": {"period": "5d",  "interval": "1d",  "mav": None},
    "1mo": {"period": "1mo", "interval": "1d",  "mav": (5, 10)},
    "6mo": {"period": "6mo", "interval": "1d",  "mav": (10, 30)},
}

# ── Fundamental fields to cache ───────────────────────────────────────────────
_FUND_FIELDS = [
    "forwardPE", "trailingPE", "trailingPegRatio", "enterpriseToEbitda",
    "priceToSalesTrailing12Months", "freeCashflow", "marketCap",
    "revenueGrowth", "earningsGrowth", "grossMargins", "operatingMargins",
    "returnOnEquity", "returnOnAssets", "debtToEquity",
    "currentRatio", "quickRatio", "beta",
]


def safe_name(s: str) -> str:
    return "".join(c if c.isalnum() or c in " _-" else "_" for c in s).strip().replace(" ", "_")


def fetch_prices(ticker: str, period: str, interval: str) -> pd.DataFrame:
    df = yf.Ticker(ticker).history(period=period, interval=interval)
    if df.empty:
        return df
    if df.index.tz is not None:
        df.index = df.index.tz_convert(None)
    return df[["Open", "High", "Low", "Close", "Volume"]]


def fetch_news(ticker: str) -> list[dict]:
    articles = yf.Ticker(ticker).news or []
    results = []
    for item in articles[:NEWS_COUNT]:
        content  = item.get("content", {})
        pub_date = content.get("pubDate", "")
        if pub_date:
            try:
                pub_date = datetime.fromisoformat(
                    pub_date.replace("Z", "+00:00")
                ).strftime("%Y-%m-%d %H:%M UTC")
            except ValueError:
                pass
        results.append({
            "title":     content.get("title", "N/A"),
            "publisher": content.get("provider", {}).get("displayName", "N/A"),
            "published": pub_date,
            "summary":   content.get("summary", ""),
            "url":       content.get("canonicalUrl", {}).get("url", "N/A"),
        })
    return results


def fetch_fundamentals(ticker: str, folder: Path) -> dict:
    """Fetch and cache fundamentals.json for a ticker."""
    cache = folder / "fundamentals.json"
    try:
        info = yf.Ticker(ticker).info or {}
        subset = {k: info.get(k) for k in _FUND_FIELDS}
        with cache.open("w") as f:
            json.dump(subset, f, indent=2)
        return subset
    except Exception as e:
        return {"error": str(e)}


def save_candlestick(df: pd.DataFrame, ticker: str, period_label: str,
                     mav_cfg, output_path: Path) -> None:
    if len(df) < 3:
        return
    kwargs = dict(
        type="candle",
        style="charles",
        title=f"{ticker} — {period_label}",
        ylabel="Price (USD)",
        volume=True,
        figsize=(14, 8),
        savefig=str(output_path),
        show_nontrading=False,
        warn_too_much_data=len(df) + 1,
    )
    if mav_cfg and len(df) > max(mav_cfg):
        kwargs["mav"] = mav_cfg
    mpf.plot(df, **kwargs)


def process_ticker(ticker: str, company: str, sector: str) -> dict:
    folder = RESULTS_DIR / sector / f"{safe_name(company)}_{ticker}"
    folder.mkdir(parents=True, exist_ok=True)

    result = {
        "ticker": ticker, "company": company, "sector": sector,
        "periods": {}, "news": False, "fundamentals": False,
    }

    # Price data
    for label, cfg in PERIODS.items():
        try:
            df = fetch_prices(ticker, cfg["period"], cfg["interval"])
            if df.empty:
                result["periods"][label] = "no_data"
                continue
            df.to_csv(folder / f"{ticker}_{label}.csv")
            save_candlestick(df, ticker, label, cfg["mav"],
                             folder / f"{ticker}_{label}_candlestick.png")
            result["periods"][label] = f"ok ({len(df)} bars)"
        except Exception as e:
            result["periods"][label] = f"error: {e}"

    # News
    try:
        articles = fetch_news(ticker)
        if articles:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            (folder / f"{ticker}_news_{timestamp}.json").write_text(
                json.dumps(articles, indent=2)
            )
            result["news"] = f"ok ({len(articles)} articles)"
    except Exception as e:
        result["news"] = f"error: {e}"

    # Fundamentals
    try:
        data = fetch_fundamentals(ticker, folder)
        result["fundamentals"] = "ok" if "error" not in data else f"error: {data['error']}"
    except Exception as e:
        result["fundamentals"] = f"error: {e}"

    return result


def main():
    sectors = load_companies()
    total   = sum(len(v) for v in sectors.values())
    print(f"Fetching data for {total} companies across {len(sectors)} sectors\n")

    all_results = []
    processed   = 0

    for sector, companies in sectors.items():
        print(f"\n{'='*60}")
        print(f"  {sector}  ({len(companies)} companies)")
        print(f"{'='*60}")
        for info in companies:
            processed += 1
            ticker, company = info["ticker"], info["name"]
            print(f"  [{processed:>2}/{total}] {ticker:<6}  {company}")
            result = process_ticker(ticker, company, sector)
            all_results.append(result)
            for label, status in result["periods"].items():
                icon = "+" if status.startswith("ok") else "-"
                print(f"           {icon} {label}: {status}")
            print(f"           news: {result['news']}   fundamentals: {result['fundamentals']}")

    RESULTS_DIR.mkdir(exist_ok=True)
    summary = {
        "generated_at": datetime.now().isoformat(),
        "total_companies": total,
        "results": all_results,
    }
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2))

    ok = sum(1 for r in all_results
             if all(v.startswith("ok") for v in r["periods"].values()))
    print(f"\nDone. {ok}/{total} companies fully successful.")
    print(f"Results saved in: {RESULTS_DIR}/")


if __name__ == "__main__":
    main()
