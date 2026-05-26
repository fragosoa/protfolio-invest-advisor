# Quantitative Investment Engine

A modular, Python-based portfolio analysis system that screens 39 publicly traded companies across 6 sectors, scores them on 10 analytical dimensions, and allocates a configurable capital budget with full risk controls.

---

## Overview

The engine combines technical analysis, fundamental data, news sentiment (keyword-based and LLM-powered), and macro regime detection to produce daily GO/NO-GO decisions and an optimised portfolio allocation — all from local data files.

**39 companies · 6 sectors · 10 scoring dimensions · $200 portfolio (configurable)**

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure API keys (optional but recommended)
cp .env.example .env
# Edit .env with your OpenAI key and Gmail SMTP credentials

# 3. Fetch fresh market data
python fetch_data.py

# 4. Run portfolio analysis
python portfolio_analysis.py

# 5. Or run the full pipeline in one command
python run_daily.py
```

---

## Project Structure

```
investing/
├── engine/                        # Core analysis modules
│   ├── config.py                  # Constants, weights, company registry
│   ├── regime.py                  # Market regime detection (SPY/VIX/DXY)
│   ├── technical.py               # RSI, MACD, ADX, EMA, breakout detection
│   ├── fundamentals.py            # Valuation + quality (P/E, ROE, debt)
│   ├── risk_metrics.py            # Sharpe, Sortino, ATR, max drawdown
│   ├── relative_strength.py       # Performance vs SPY / QQQ
│   ├── correlation.py             # Correlation matrix, beta, concentration
│   ├── sizing.py                  # ATR-based sizing, Kelly criterion
│   ├── event_risk.py              # Earnings dates, FOMC/CPI calendar
│   ├── scoring.py                 # 10-dimension composite scorer
│   ├── decision.py                # Dynamic GO/NO-GO with regime thresholds
│   ├── allocation.py              # Portfolio construction with all caps
│   ├── confidence.py              # Signal agreement → HIGH/MEDIUM/LOW
│   ├── explainability.py          # Factor contributions and rationale
│   ├── portfolio_intel.py         # Portfolio beta, volatility, stress tests
│   ├── output.py                  # CSV writer, console display, email HTML
│   └── nlp/
│       ├── keywords.py            # Enhanced keyword NLP (categorised)
│       └── openai_nlp.py          # GPT-4o-mini NLP (requires API key)
│
├── notifier/
│   └── email_sender.py            # SMTP email with CSV attachment
│
├── backtesting/                   # Walk-forward backtesting framework (skeleton)
│   ├── engine.py
│   └── metrics.py
│
├── sectors/                       # Company lists per sector (CSV)
│   ├── China.csv
│   ├── Cloud.csv
│   ├── Energy.csv
│   ├── HArdware.csv
│   ├── Metals.csv
│   └── Tech.csv
│
├── results/                       # Generated data (git-ignored)
│   ├── {Sector}/{Company}_{TICKER}/
│   │   ├── {TICKER}_5d.csv
│   │   ├── {TICKER}_1wk.csv
│   │   ├── {TICKER}_1mo.csv
│   │   ├── {TICKER}_6mo.csv
│   │   ├── {TICKER}_{period}_candlestick.png
│   │   ├── {TICKER}_news_{YYYYMMDD_HHMM}.json
│   │   └── fundamentals.json
│   ├── portfolio_analysis_{YYYYMMDD}.csv
│   ├── portfolio_intel_{YYYYMMDD}.json
│   └── summary.json
│
├── fetch_data.py                  # Data fetcher (prices + news + fundamentals)
├── portfolio_analysis.py          # Main analysis orchestrator
├── run_daily.py                   # Full pipeline + email notification
├── requirements.txt
├── .env.example                   # API key and SMTP config template
└── quant-engine-cheatsheet.md     # Reference guide for all metrics/concepts
```

---

## Sectors & Companies

| Sector | Count | Tickers |
|--------|-------|---------|
| China | 5 | TCEHY, BABA, JD, BIDU, PDD |
| Cloud | 10 | MSFT, GOOGL, AMZN, META, ORCL, CRM, ADBE, PLTR, NOW, SNOW |
| Energy | 5 | XOM, CVX, COP, SLB, OXY |
| HArdware | 5 | AAPL, TSLA, NFLX, CSCO, ANET |
| Metals | 4 | NEM, GOLD, FNV, WPM |
| Tech | 10 | NVDA, AMD, AVGO, TSM, ASML, QCOM, INTC, MU, SMCI, ARM |

---

## Analysis Pipeline

```
fetch_data.py                    portfolio_analysis.py
─────────────────                ─────────────────────────────────────────
yfinance API                     [1] Market regime (SPY/VIX/DXY)
   │                             [2] Score all 39 companies (10 dimensions)
   ├─ OHLCV CSVs (4 periods)     [3] Correlation matrix
   ├─ Candlestick PNGs           [4] GO/NO-GO decisions (regime-adjusted)
   ├─ News JSON                  [5] Portfolio allocation ($200)
   └─ fundamentals.json          [6] Confidence + explainability + stress tests
                                 [7] Write CSV + JSON + console report
```

---

## Scoring System

Each company is scored on 10 dimensions (0–10 scale):

| Dim | Name | Weight | Source |
|-----|------|--------|--------|
| S1 | Short-term momentum | 15% | 5d + 1wk price action |
| S2 | Medium-term trend | 15% | 1mo MA(5), MA(10) |
| S3 | Macro structural trend | 13% | 6mo MA(10), MA(30), golden/death cross |
| S4 | Volume conviction | 7% | Up-day vs down-day volume ratio |
| S5 | News sentiment (keywords) | 10% | Categorised keyword NLP with recency weighting |
| S5b | News sentiment (LLM) | 5% | GPT-4o-mini contextual analysis |
| S6 | Technical structure | 10% | RSI, MACD, ADX, EMA50/200, breakout |
| S7 | Relative strength | 10% | Performance vs SPY and QQQ |
| S8 | Valuation | 7% | Forward P/E, PEG, EV/EBITDA, FCF yield |
| S9 | Fundamental quality | 5% | ROE, debt/equity, current ratio, margins |
| S10 | Risk-adjusted | 3% | Sharpe ratio, max drawdown, ATR |

**Composite = Σ(score × weight)**

---

## Market Regime

The regime engine fetches SPY, QQQ, VIX, 10Y yield, and DXY daily to classify the macro environment:

| Regime | Condition | Capital Deployed | GO Threshold |
|--------|-----------|-----------------|--------------|
| BULL | SPY > MA200, VIX < 20 | 100% | 7.0 |
| NEUTRAL | SPY between MA50/MA200, or VIX 20–30 | 80% | 7.5 |
| BEAR | SPY < MA200, or VIX > 30 | 60% | 8.0 |

In BEAR mode, 40% of capital is held as cash and the GO threshold rises to 8.0.

---

## GO / NO-GO Decision Rules

**AUTO NO-GO** (regardless of score):
- Material negative event in news (fraud, SEC investigation, earnings miss + guidance cut, CEO resignation)
- 6-month structural downtrend: price below a falling MA(30)
- Earnings announcement within 3 days (position not opened)

**AUTO GO** (must still pass sector cap):
- Composite score ≥ regime threshold (7.0 / 7.5 / 8.0) with no auto-veto

**CONDITIONAL GO:**
- Score 5.0 to threshold: GO only if sector has fewer than 2 other GOs

---

## Portfolio Allocation Rules

| Rule | Value |
|------|-------|
| Total capital | $200 (configurable in `engine/config.py`) |
| Max per sector | 30% ($60) |
| Max per company | 15% ($30) |
| Min per GO position | $4.00 |
| ATR-based cap | 2-ATR stop × 1% risk per trade |
| Correlation penalty | −30% weight if corr > 0.85 with higher-ranked GO |
| Event risk reduction | −30% allocation if earnings within 7 days |

Allocation weights are proportional to composite score, then iteratively scaled to enforce all caps simultaneously.

---

## Output Files

### `results/portfolio_analysis_{YYYYMMDD}.csv`

Main output. 39 company rows + 1 TOTAL row, sorted GO first.

| Column | Description |
|--------|-------------|
| Sector, Ticker, Company | Identity |
| Score_Momentum_5d … Score_Risk | All 10 dimension scores |
| Composite_Score | Weighted composite (0–10) |
| Decision | GO / NO-GO |
| Confidence | HIGH / MEDIUM / LOW |
| Top_Factor | Strongest contributing dimension |
| Risk_Flag | Weakest dimension (biggest drag) |
| Event_Risk_Flag | YES if earnings or macro event imminent |
| Allocation_Pct | % of portfolio allocated |
| Amount_USD | Dollar amount to invest |
| Rationale | One-line explanation of the decision |

### `results/portfolio_intel_{YYYYMMDD}.json`

Portfolio-level metadata: regime state, portfolio beta, sector exposure, and stress test results for 5 scenarios (tech selloff, energy collapse, China selloff, recession, rate spike).

---

## Confidence Levels

Each GO position receives a conviction level based on how many independent signals agree:

- **HIGH** (>75% agreement) — most dimensions positive, regime supportive
- **MEDIUM** (50–75% agreement) — majority positive but some divergence
- **LOW** (<50% agreement) — conflicting signals, proceed with caution

---

## News Intelligence

### Keyword NLP (`engine/nlp/keywords.py`)
- 6 positive categories: earnings beats, guidance raises, analyst upgrades, business wins, macro tailwinds, AI/energy/thematic narratives
- 6 negative categories: earnings misses, guidance cuts, analyst downgrades, layoffs/write-downs, regulatory actions, macro headwinds
- Severity tiers: CRITICAL / MAJOR / MINOR
- Temporal weighting: articles within 7 days get 2× weight
- Divergence detection: positive news + falling price (or vice versa)

### LLM NLP (`engine/nlp/openai_nlp.py`)
Uses GPT-4o-mini for contextual analysis beyond keyword matching. Detects structural narrative shifts, event severity, and price-news divergence. Falls back to keyword analysis automatically when no API key is configured.

To activate: set `OPENAI_API_KEY` in your `.env` file.

---

## Email Notifications

Configure SMTP in `.env` to receive daily HTML emails with:
- GO positions table with conviction levels and rationales
- Portfolio metrics (beta, cash held, risk profile)
- Stress test results
- Attached CSV

**Gmail setup:**
1. Enable 2-factor authentication on your Google account
2. Visit [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
3. Create an App Password → copy the 16-character code
4. Set `SMTP_PASS` to that code in `.env`

---

## Daily Automation (macOS cron)

```bash
crontab -e

# Run Monday–Friday at 7:00 AM
0 7 * * 1-5 cd /Users/adolfofragoso/Documents/projects/investing && python run_daily.py >> logs/daily.log 2>&1
```

---

## Configuration

All key parameters live in [`engine/config.py`](engine/config.py):

```python
TOTAL_USD    = 200.0    # total portfolio capital
SECTOR_CAP   = 0.30     # max 30% per sector
COMPANY_CAP  = 0.15     # max 15% per company
COMPANY_MIN  = 4.0      # min $4 per GO position

GO_THRESHOLD = {
    "BULL":    7.0,
    "NEUTRAL": 7.5,
    "BEAR":    8.0,
}

SCORE_WEIGHTS = {
    "s1_momentum":     0.15,
    "s2_trend_1mo":    0.15,
    "s3_trend_6mo":    0.13,
    ...
}
```

---

## Backtesting (Skeleton)

`backtesting/engine.py` provides the `WalkForwardBacktest` class framework. `backtesting/metrics.py` computes CAGR, Sharpe, Sortino, max drawdown, win rate, and profit factor.

Full backtesting requires a `fetch_historical.py` to build multi-year price archives — not yet implemented.

---

## Limitations & Known Gaps

| Component | Status | Notes |
|-----------|--------|-------|
| Dark pool / options flow | Not implemented | Requires paid data feed (e.g. Unusual Whales) |
| Full backtesting | Skeleton only | Needs multi-year historical data fetch |
| Adaptive learning | Not implemented | Requires 6+ months of run history |
| Exit strategy | Not in scope | This is a screening tool, not a trade management system |
| Insider transactions | Partial | `yfinance.info` has some insider data but inconsistently |

---

## Dependencies

```
yfinance>=0.2.40      # market data
pandas>=2.0           # data manipulation
numpy>=1.26           # numerical operations
mplfinance>=0.12      # candlestick charts
openai>=1.30          # LLM news analysis (optional)
python-dotenv>=1.0    # .env file loading
scipy>=1.11           # statistical functions
```

Install: `pip install -r requirements.txt`

---

## Disclaimer

This tool is for **educational and research purposes only**. It does not constitute financial advice. Past analysis results do not guarantee future performance. Always conduct your own research before making investment decisions.
