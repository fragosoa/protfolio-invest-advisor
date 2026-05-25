import pandas as pd
import mplfinance as mpf

CSV_FILE = "AAPL_2026-04-15_to_2026-05-15.csv"

df = pd.read_csv(CSV_FILE, index_col="Date", parse_dates=True)
df.index = pd.DatetimeIndex(df.index)

mpf.plot(
    df,
    type="candle",
    style="charles",
    title="AAPL — Apr 15 to May 15, 2026",
    ylabel="Price (USD)",
    volume=True,
    mav=(5, 10),
    figsize=(14, 8),
    savefig="AAPL_candlestick.png",
    show_nontrading=False,
)

print("Chart saved to AAPL_candlestick.png")
