"""Correlation & concentration engine — Component #4.

Builds a correlation matrix across all 39 tickers (using 6mo daily close),
computes beta vs SPY, and applies a concentration penalty when two GO positions
are highly correlated.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from engine.config import CORR_PENALTY_THRESHOLD
from engine import relative_strength as _rs_mod


def build_price_matrix(ticker_data: dict[str, pd.Series]) -> pd.DataFrame:
    """
    Build a DataFrame of daily close prices aligned by date.

    ticker_data: {ticker: close_series}
    """
    df = pd.DataFrame(ticker_data).dropna(how="all")
    return df.ffill().bfill()


def correlation_matrix(price_df: pd.DataFrame) -> pd.DataFrame:
    return price_df.pct_change().dropna().corr()


def beta_vs_spy(close: pd.Series) -> float:
    """Simple OLS beta of ticker vs SPY over the 6mo period."""
    spy = _rs_mod._fetch_benchmark("SPY")
    try:
        aligned = pd.concat([close.rename("t"), spy.rename("b")], axis=1).dropna()
        if len(aligned) < 10:
            return 1.0
        t_ret = aligned["t"].pct_change().dropna()
        b_ret = aligned["b"].pct_change().dropna()
        cov   = np.cov(t_ret, b_ret)[0, 1]
        var   = np.var(b_ret)
        return float(cov / var) if var else 1.0
    except Exception:
        return 1.0


def apply_correlation_penalties(
    go_items: list[dict],
    corr_matrix: pd.DataFrame,
) -> list[dict]:
    """
    For each pair of GO items with correlation > CORR_PENALTY_THRESHOLD,
    reduce the weight of the lower-ranked (lower composite score) position by 30 %.

    ``go_items`` must already be sorted by composite_score descending.
    ``weight`` key in each item is modified in-place.
    Returns the modified list.
    """
    for i, item_i in enumerate(go_items):
        for j in range(i + 1, len(go_items)):
            item_j = go_items[j]
            t1 = item_i["ticker"]
            t2 = item_j["ticker"]
            if t1 in corr_matrix.columns and t2 in corr_matrix.columns:
                corr = corr_matrix.loc[t1, t2]
                if corr > CORR_PENALTY_THRESHOLD:
                    # Penalise lower-ranked (item_j, since sorted desc)
                    item_j["weight"] = item_j.get("weight", 1.0) * 0.70
                    item_j.setdefault("notes", []).append(
                        f"correlation penalty vs {t1} ({corr:.2f})"
                    )
    return go_items


def concentration_report(go_items: list[dict], corr_matrix: pd.DataFrame) -> dict:
    """Return a summary of pairwise correlations among GO positions."""
    tickers = [d["ticker"] for d in go_items]
    pairs = []
    for i, t1 in enumerate(tickers):
        for t2 in tickers[i + 1:]:
            if t1 in corr_matrix.columns and t2 in corr_matrix.columns:
                corr = float(corr_matrix.loc[t1, t2])
                pairs.append({"t1": t1, "t2": t2, "corr": round(corr, 3)})
    pairs.sort(key=lambda x: -x["corr"])
    high_corr = [p for p in pairs if p["corr"] > CORR_PENALTY_THRESHOLD]
    return {
        "pairs":      pairs,
        "high_corr":  high_corr,
        "avg_corr":   round(float(np.mean([p["corr"] for p in pairs])), 3) if pairs else 0.0,
    }
