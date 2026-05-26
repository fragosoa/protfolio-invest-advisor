"""Earnings & event risk engine — Component #10.

Checks upcoming earnings dates and a hardcoded macro event calendar.
Returns flags and an allocation reduction factor when an event is imminent.
"""

from __future__ import annotations
from datetime import date, timedelta
import yfinance as yf
from engine.config import EARNINGS_REDUCE_DAYS, EARNINGS_REDUCE_PCT

TODAY = date.today()

# ── Hardcoded 2026 FOMC / CPI calendar ────────────────────────────────────────
# Add more dates as the year progresses.
FOMC_DATES_2026 = [
    date(2026, 1, 29), date(2026, 3, 19), date(2026, 5, 7),
    date(2026, 6, 18), date(2026, 7, 30), date(2026, 9, 17),
    date(2026, 11, 5), date(2026, 12, 17),
]
CPI_DATES_2026 = [
    date(2026, 1, 14), date(2026, 2, 11), date(2026, 3, 11),
    date(2026, 4, 10), date(2026, 5, 13), date(2026, 6, 10),
    date(2026, 7, 14), date(2026, 8, 12), date(2026, 9, 11),
    date(2026, 10, 14), date(2026, 11, 12), date(2026, 12, 11),
]


def _days_until(d: date) -> int:
    return (d - TODAY).days


def next_fomc() -> date | None:
    upcoming = [d for d in FOMC_DATES_2026 if _days_until(d) >= 0]
    return min(upcoming, key=_days_until) if upcoming else None


def next_cpi() -> date | None:
    upcoming = [d for d in CPI_DATES_2026 if _days_until(d) >= 0]
    return min(upcoming, key=_days_until) if upcoming else None


def fetch_earnings_date(ticker: str) -> date | None:
    """Fetch the next earnings date for a ticker via yfinance."""
    try:
        cal = yf.Ticker(ticker).calendar
        if cal is None:
            return None
        # calendar may be a dict or a DataFrame depending on yfinance version
        if isinstance(cal, dict):
            ts = cal.get("Earnings Date")
            if ts:
                if hasattr(ts, "__iter__") and not isinstance(ts, str):
                    ts = list(ts)[0]
                return _parse_date(ts)
        else:
            # DataFrame format
            try:
                ts = cal.loc["Earnings Date"].iloc[0]
                return _parse_date(ts)
            except Exception:
                pass
    except Exception:
        pass
    return None


def _parse_date(ts) -> date | None:
    try:
        if isinstance(ts, date):
            return ts
        import pandas as pd
        return pd.Timestamp(ts).date()
    except Exception:
        return None


def check(ticker: str) -> dict:
    """
    Return event risk information and an allocation reduction factor.

    ``reduction_factor`` = 1.0 means no reduction.
    ``reduction_factor`` = 0.7 means reduce allocation by 30 %.
    """
    earnings = fetch_earnings_date(ticker)
    fomc     = next_fomc()
    cpi      = next_cpi()

    earnings_days  = _days_until(earnings) if earnings else None
    fomc_days      = _days_until(fomc)     if fomc     else None
    cpi_days       = _days_until(cpi)      if cpi      else None

    imminent_earnings = (earnings_days is not None and 0 <= earnings_days <= EARNINGS_REDUCE_DAYS)
    imminent_fomc     = (fomc_days is not None and 0 <= fomc_days <= 2)
    imminent_cpi      = (cpi_days  is not None and 0 <= cpi_days  <= 1)

    flags: list[str] = []
    reduction = 1.0

    if imminent_earnings:
        flags.append(f"earnings in {earnings_days}d")
        reduction *= (1 - EARNINGS_REDUCE_PCT)
    if imminent_fomc:
        flags.append(f"FOMC in {fomc_days}d")
        reduction *= 0.90
    if imminent_cpi:
        flags.append(f"CPI in {cpi_days}d")
        reduction *= 0.95

    return {
        "earnings_date":       str(earnings)    if earnings else None,
        "earnings_days":       earnings_days,
        "fomc_date":           str(fomc)         if fomc else None,
        "fomc_days":           fomc_days,
        "cpi_date":            str(cpi)          if cpi  else None,
        "cpi_days":            cpi_days,
        "imminent_earnings":   imminent_earnings,
        "flags":               flags,
        "reduction_factor":    round(reduction, 4),
        "event_risk_flag":     bool(flags),
    }
