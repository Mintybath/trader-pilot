"""
indicators/vwap.py

VWAP (Volume Weighted Average Price) -- the average price a stock has
traded at today, weighted by how much volume traded at each price. It
answers "is the current price above or below what most of today's trading
has actually happened at?", which is a common intraday reference line:
price above VWAP suggests buyers are in control today, below suggests
sellers are.

Critically, VWAP is a *session* statistic -- it must reset to zero at the
start of each new trading day. If it were left to accumulate across many
days of pulled history, "VWAP" would stop meaning "today's volume-weighted
price" and start meaning something closer to "the last two months' average",
which isn't what anyone means when they refer to VWAP intraday.
"""

import pandas as pd


def vwap(df: pd.DataFrame) -> pd.Series:
    """
    Compute session-reset VWAP.

    Parameters
    ----------
    df : pd.DataFrame
        Must have columns High, Low, Close, Volume, and session_date (the
        last one is added by data/fetch.py from each candle's calendar
        date, and is what defines "a session" here).

    Method
    ------
    1. typical_price = (High + Low + Close) / 3 -- a single representative
       price for the candle (using the full H/L/C range rather than just
       Close smooths out picking one arbitrary point in the candle).
    2. Running total of (typical_price * Volume), reset at the start of
       each session_date group.
    3. Running total of Volume, reset the same way.
    4. VWAP = running (price * volume) / running volume.

    Returns a pd.Series aligned to df's index.
    """
    typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
    price_times_volume = typical_price * df["Volume"]

    cumulative_pv = price_times_volume.groupby(df["session_date"]).cumsum()
    cumulative_volume = df["Volume"].groupby(df["session_date"]).cumsum()

    return cumulative_pv / cumulative_volume
