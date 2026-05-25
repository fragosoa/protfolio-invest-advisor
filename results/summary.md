# Investment Research — Results Summary

Generated: **2026-05-15**  
Sectors: **6** | Companies: **39** | Files generated: **352**

---

## Overview

This folder contains stock price data, candlestick charts, and news articles for 39 companies across 6 sectors. Data is fetched via `yfinance` (Yahoo Finance) and organized one folder per company, grouped by sector.

---

## Folder Structure

```
results/
├── summary.json              ← Machine-readable run log (status per ticker/period)
├── summary.md                ← This file
│
├── China/
│   └── {Company}_{TICKER}/
│       ├── {TICKER}_5d.csv
│       ├── {TICKER}_5d_candlestick.png
│       ├── {TICKER}_1wk.csv
│       ├── {TICKER}_1wk_candlestick.png
│       ├── {TICKER}_1mo.csv
│       ├── {TICKER}_1mo_candlestick.png
│       ├── {TICKER}_6mo.csv
│       ├── {TICKER}_6mo_candlestick.png
│       └── {TICKER}_news_{YYYYMMDD_HHMM}.json
│
├── Cloud/       (same structure)
├── Energy/      (same structure)
├── HArdware/    (same structure)
├── Metals/      (same structure)
└── Tech/        (same structure)
```

Each company gets its own folder named `{CompanyName}_{TICKER}`. Inside it you will always find **4 CSV files**, **4 chart images**, and **1 news file**.

---

## Sectors & Companies

| Sector    | Companies | Tickers |
|-----------|-----------|---------|
| China     | 5  | TCEHY, BABA, JD, BIDU, PDD |
| Cloud     | 10 | MSFT, GOOGL, AMZN, META, ORCL, CRM, ADBE, PLTR, NOW, SNOW |
| Energy    | 5  | XOM, CVX, COP, SLB, OXY |
| HArdware  | 5  | AAPL, TSLA, NFLX, CSCO, ANET |
| Metals    | 4  | NEM, GOLD, FNV, WPM |
| Tech      | 10 | NVDA, AMD, AVGO, TSM, ASML, QCOM, INTC, MU, SMCI, ARM |

---

## Time Periods

Four time windows are captured for every company, each serving a different analytical purpose.

### `5d` — Last 5 Trading Days (Intraday view)
- **File pattern:** `{TICKER}_5d.csv` / `{TICKER}_5d_candlestick.png`
- **Granularity:** 1-hour bars
- **Typical row count:** ~29 bars (5 days × ~6.5 trading hours)
- **Use case:** Short-term momentum, intraday volatility, reaction to recent news. Each candle represents one hour of trading activity. Moving averages (10, 20) are overlaid when data is sufficient.

### `1wk` — Last Trading Week (Daily view of same week)
- **File pattern:** `{TICKER}_1wk.csv` / `{TICKER}_1wk_candlestick.png`
- **Granularity:** 1-day bars
- **Typical row count:** 5 bars (one per trading day, Mon–Fri)
- **Use case:** A clean daily summary of the past week — easier to compare day-by-day performance without intraday noise. No moving averages (too few data points to be meaningful).

### `1mo` — Last Month
- **File pattern:** `{TICKER}_1mo.csv` / `{TICKER}_1mo_candlestick.png`
- **Granularity:** 1-day bars
- **Typical row count:** ~23 bars (~22 trading days)
- **Use case:** Medium-term trend, support/resistance levels, monthly performance. Moving averages (5, 10) highlight short-term trend direction within the month.

### `6mo` — Last 6 Months
- **File pattern:** `{TICKER}_6mo.csv` / `{TICKER}_6mo_candlestick.png`
- **Granularity:** 1-day bars
- **Typical row count:** ~124 bars (~126 trading days)
- **Use case:** Macro trend, longer-term support/resistance, drawdowns and recoveries. Moving averages (10, 30) smooth out noise to reveal the structural direction.

---

## CSV Format

Each CSV file has the following columns:

| Column   | Description |
|----------|-------------|
| `Datetime` / `Date` | Timestamp of the bar (hourly for `5d`, daily for others) |
| `Open`   | Price at the start of the bar |
| `High`   | Highest price reached during the bar |
| `Low`    | Lowest price reached during the bar |
| `Close`  | Price at the end of the bar |
| `Volume` | Number of shares traded during the bar |

Prices are in **USD** for all US-listed tickers. OTC-traded ADRs (e.g., TCEHY) are also quoted in USD.

---

## Candlestick Charts

Each period produces one PNG chart saved alongside its CSV. All charts follow the same visual conventions:

- **Green candle** — the closing price was higher than the open (up day/hour)
- **Red candle** — the closing price was lower than the open (down day/hour)
- **Wick (thin line above/below body)** — the High and Low reached during that bar
- **Volume bars** — shown at the bottom, colored to match the candle direction
- **Moving average lines** — overlaid in orange/amber when the period has enough data:

| Period | Moving Averages |
|--------|----------------|
| `5d`   | 10-bar MA, 20-bar MA (hourly) |
| `1wk`  | None (only 5 data points) |
| `1mo`  | 5-day MA, 10-day MA |
| `6mo`  | 10-day MA, 30-day MA |

Weekend and overnight gaps are automatically hidden so the chart shows only trading hours without empty space.

---

## News Files

Each company folder contains one JSON news file named:

```
{TICKER}_news_{YYYYMMDD_HHMM}.json
```

The timestamp in the filename reflects **when the data was fetched**, not when the articles were published. Re-running the script adds a new timestamped file, preserving the history of fetches without overwriting prior snapshots.

### News JSON structure

```json
[
  {
    "title":     "Article headline",
    "publisher": "Yahoo Finance",
    "published": "2026-05-11 10:00 UTC",
    "summary":   "First 200+ characters of the article body...",
    "url":       "https://..."
  },
  ...
]
```

Up to **20 articles** are returned per ticker. Articles are sourced from Yahoo Finance's news feed and cover a mix of company-specific news, sector analysis, and broader market commentary that mentions the ticker.

---

## Run Log (`summary.json`)

The `summary.json` at the root of `results/` is a machine-readable log of the full run:

```json
{
  "generated_at": "2026-05-15T08:12:33",
  "total_companies": 39,
  "results": [
    {
      "ticker": "AAPL",
      "company": "Apple",
      "sector": "HArdware",
      "periods": {
        "5d":  "ok (29 bars)",
        "1wk": "ok (5 bars)",
        "1mo": "ok (23 bars)",
        "6mo": "ok (124 bars)"
      },
      "news": "ok (10 articles)"
    },
    ...
  ]
}
```

Any failures are recorded as `"error: <message>"` or `"no_data"` rather than `"ok (...)"`, making it easy to spot and reprocess any tickers that failed.

---

## Re-running the Script

To refresh all data with the latest prices and news:

```bash
python fetch_aapl.py
```

- Existing CSVs and charts are **overwritten** (same filename, no timestamp)
- News files are **additive** — each run appends a new timestamped JSON, so historical fetches are preserved
- The `summary.json` is always overwritten with the latest run's results
