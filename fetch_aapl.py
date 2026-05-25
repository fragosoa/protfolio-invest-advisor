import json
import pandas as pd
import yfinance as yf
import mplfinance as mpf
from datetime import datetime
from pathlib import Path

SECTORS_DIR = Path("sectors")
RESULTS_DIR = Path("results")
NEWS_COUNT = 20

# Each period: yfinance period param, interval, and optional moving averages
PERIODS = {
    "5d":  {"period": "5d",  "interval": "1h",  "mav": (10, 20)},
    "1wk": {"period": "5d",  "interval": "1d",  "mav": None},
    "1mo": {"period": "1mo", "interval": "1d",  "mav": (5, 10)},
    "6mo": {"period": "6mo", "interval": "1d",  "mav": (10, 30)},
}


def load_sectors() -> dict[str, list[dict]]:
    sectors = {}
    for csv_file in sorted(SECTORS_DIR.glob("*.csv")):
        sector_name = csv_file.stem
        df = pd.read_csv(csv_file, encoding="latin-1")
        companies = []
        for _, row in df.iterrows():
            name = str(row.iloc[0]).strip()
            ticker = str(row.iloc[1]).strip()
            if name and ticker and name != "Empresa":
                companies.append({"name": name, "ticker": ticker})
        sectors[sector_name] = companies
    return sectors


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
        content = item.get("content", {})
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

    result = {"ticker": ticker, "company": company, "sector": sector,
              "periods": {}, "news": False}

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

    return result


def main():
    sectors = load_sectors()
    total = sum(len(v) for v in sectors.values())
    print(f"Sectors: {len(sectors)}  |  Companies: {total}\n")

    all_results = []
    processed = 0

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
            print(f"           news: {result['news']}")

    RESULTS_DIR.mkdir(exist_ok=True)
    summary = {
        "generated_at": datetime.now().isoformat(),
        "total_companies": total,
        "results": all_results,
    }
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2))

    ok = sum(
        1 for r in all_results
        if all(v.startswith("ok") for v in r["periods"].values())
    )
    print(f"\nDone. {ok}/{total} companies fully successful.")
    print(f"Results saved in: {RESULTS_DIR}/")


if __name__ == "__main__":
    main()
