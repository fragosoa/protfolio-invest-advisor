"""Walk-forward backtesting engine — Component #19 (skeleton).

TODO: Implement full backtesting by downloading multi-year historical data.
      Requires a separate fetch_historical.py to build the data store first.

Current state: framework scaffolding with metrics computation ready.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable
import pandas as pd


@dataclass
class BacktestConfig:
    start_date:      date
    end_date:        date
    rebalance_freq:  str   = "monthly"   # "weekly" | "monthly" | "quarterly"
    initial_capital: float = 200.0
    commission_pct:  float = 0.001       # 0.1 % per trade


@dataclass
class BacktestResult:
    config:          BacktestConfig
    equity_curve:    list[float] = field(default_factory=list)
    trade_log:       list[dict]  = field(default_factory=list)
    period_returns:  list[float] = field(default_factory=list)
    metrics:         dict        = field(default_factory=dict)


def _rebalance_dates(config: BacktestConfig) -> list[date]:
    """Generate rebalance dates between start and end."""
    dates   = []
    current = config.start_date
    delta   = {
        "weekly":    timedelta(weeks=1),
        "monthly":   timedelta(days=30),
        "quarterly": timedelta(days=90),
    }.get(config.rebalance_freq, timedelta(days=30))

    while current <= config.end_date:
        dates.append(current)
        current += delta
    return dates


class WalkForwardBacktest:
    """
    Walk-forward backtesting framework.

    Usage (once historical data is available):
        def my_strategy(date, price_data):
            # Return {ticker: weight} allocation dict
            ...

        bt = WalkForwardBacktest(BacktestConfig(
            start_date=date(2024, 1, 1),
            end_date=date(2026, 1, 1),
        ))
        result = bt.run(my_strategy, historical_price_data)
        print(result.metrics)
    """

    def __init__(self, config: BacktestConfig):
        self.config = config

    def run(
        self,
        strategy_fn: Callable[[date, dict], dict],
        price_data:  dict[str, pd.DataFrame],
    ) -> BacktestResult:
        """
        Run the walk-forward backtest.

        strategy_fn(date, price_data) → {ticker: weight (0–1)}
        price_data: {ticker: OHLCV DataFrame}
        """
        result = BacktestResult(config=self.config)
        capital = self.config.initial_capital
        result.equity_curve.append(capital)

        rebalance_dates = _rebalance_dates(self.config)

        for rb_date in rebalance_dates:
            # TODO: slice price_data to data available at rb_date
            # TODO: call strategy_fn to get target weights
            # TODO: simulate trades, apply commission, update capital
            # TODO: log trades and period return
            pass

        if result.period_returns:
            from backtesting import metrics as m
            result.metrics = m.compute(
                result.equity_curve,
                result.period_returns,
                self.config.initial_capital,
            )

        return result
