"""
data/fetch.py

Thin wrapper around yfinance for pulling intraday OHLCV (Open/High/Low/Close/
Volume) candles for NIFTY and the watchlist stocks. This is the *only* place
in the project that talks to the network -- every other module works on the
pandas DataFrame this returns, so if Yahoo ever changes shape, this is the
one file to fix.

No API key, no signup, no broker account: yfinance reads Yahoo Finance's
public, free endpoints, which are ~15-20 minutes delayed. That delay is fine
here -- this project tests signal *logic* on paper, not live execution.
"""

import re

import yfinance as yf
import pandas as pd

from config import INTERVAL, PERIOD


class FetchError(Exception):
    """Raised when a ticker pull fails outright or comes back with no rows."""


# Yahoo Finance's documented limits on how far back intraday data goes, per
# candle interval. Ask for more than this and Yahoo doesn't raise an error
# or truncate gracefully -- it returns a completely empty result, with the
# real reason ("...must be within the last 60 days") buried in a message
# yfinance prints to stderr, not in anything Python-catchable. Without a
# check of our own, that surfaces as a generic "no data returned" error
# that looks identical to a typo'd ticker or a network outage -- exactly
# the silent/confusing failure this guard exists to prevent.
MAX_INTRADAY_PERIOD_DAYS = {
    "1m": 7,
    "2m": 60,
    "5m": 60,
    "15m": 60,
    "30m": 60,
    "90m": 60,
    "60m": 730,
    "1h": 730,
}


def _period_to_days(period: str) -> int | None:
    """
    Parse a yfinance period string ("60d", "7d", "3mo", "1y") into an
    approximate day count. Returns None for formats this doesn't recognize
    (e.g. "max") -- in that case we skip the proactive check below and let
    yfinance be the source of truth, rather than guessing.
    """
    match = re.fullmatch(r"(\d+)(d|mo|y)", period.strip().lower())
    if not match:
        return None
    value, unit = match.groups()
    return int(value) * {"d": 1, "mo": 30, "y": 365}[unit]


def _check_period_within_interval_limit(interval: str, period: str) -> None:
    """
    Raise FetchError *before* making any network request if `period` asks
    for more history than Yahoo provides at this `interval`. This is a hard
    limit on Yahoo's free data -- not something this tool can work around --
    so the point of failing here is to fail loudly and specifically instead
    of letting it show up later as a confusing empty result.
    """
    max_days = MAX_INTRADAY_PERIOD_DAYS.get(interval)
    if max_days is None:
        return  # daily+ interval, or one without a documented intraday cap

    requested_days = _period_to_days(period)
    if requested_days is None:
        return  # unrecognized period format -- let yfinance validate it

    if requested_days > max_days:
        raise FetchError(
            f"period='{period}' (~{requested_days} days) exceeds Yahoo Finance's "
            f"{max_days}-day history limit for interval='{interval}'. This is a hard "
            "limit on Yahoo's free intraday data, not something this tool can work "
            f"around -- lower PERIOD in config.py to '{max_days}d' or less."
        )


def fetch_ohlcv(ticker: str, interval: str = INTERVAL, period: str = PERIOD) -> pd.DataFrame:
    """
    Pull OHLCV candles for one ticker and return a clean DataFrame.

    Parameters
    ----------
    ticker : str
        Yahoo Finance ticker, e.g. "RELIANCE.NS" (the ".NS" suffix marks an
        NSE -- National Stock Exchange of India -- listing) or "^NSEI" for
        the NIFTY 50 index.
    interval : str
        Candle size, e.g. "15m". Defaults to config.INTERVAL.
    period : str
        How far back to pull, e.g. "60d". Defaults to config.PERIOD.

    Returns
    -------
    pd.DataFrame indexed by timestamp (tz-aware, IST -- Yahoo returns NSE
    data already in local exchange time), with columns:
        Open, High, Low, Close, Volume, session_date

    Raises
    ------
    FetchError
        If `period` exceeds Yahoo's documented history limit for `interval`
        (checked before any network call -- see _check_period_within_interval_limit),
        if the network request itself fails, or if it succeeds but returns
        zero rows (bad ticker, or no trading in the requested window). We
        raise rather than returning an empty/partial DataFrame so a caller
        can never silently compute indicators on missing data.
    """
    _check_period_within_interval_limit(interval, period)

    try:
        raw = yf.Ticker(ticker).history(period=period, interval=interval)
    except Exception as e:
        # yfinance can raise anything from a requests network error to an
        # SSL error depending on what went wrong -- wrap all of it in one
        # exception type so callers only ever need to catch FetchError.
        raise FetchError(f"request failed for '{ticker}': {e}") from e

    if raw.empty:
        raise FetchError(
            f"no data returned for '{ticker}' (interval={interval}, period={period}). "
            "Check the ticker symbol is correct (e.g. RELIANCE.NS, ^NSEI), your "
            "network connection, or that markets have been open in this window."
        )

    # yfinance always includes Dividends/Stock Splits columns, which are
    # end-of-day corporate-action fields and irrelevant (always 0) on
    # intraday candles -- drop them so downstream code only ever sees
    # price/volume data.
    df = raw[["Open", "High", "Low", "Close", "Volume"]].copy()

    # Tag every candle with its trading-session date (the calendar date of
    # its IST timestamp). indicators/vwap.py needs this to reset VWAP at the
    # start of each new session: without a session boundary, VWAP would keep
    # accumulating across days and stop meaning "today's volume-weighted
    # average price".
    df["session_date"] = df.index.date

    return df


def fetch_watchlist(
    tickers: list[str], interval: str = INTERVAL, period: str = PERIOD
) -> dict[str, pd.DataFrame]:
    """
    Pull OHLCV for a list of tickers, one yfinance call per ticker.

    (yfinance also offers a batch `yf.download(tickers=[...])` mode, but it
    returns a multi-index column DataFrame that's harder to read and debug --
    looping one ticker at a time keeps each result a plain, inspectable
    single-ticker DataFrame at the cost of a few extra HTTP requests, which
    is a non-issue at the manual, occasional-re-run pace this tool runs at.)

    A failure on one ticker does not abort the rest: it's printed as a
    warning and skipped, so one bad symbol in your watchlist doesn't block a
    report on every other ticker.

    Returns
    -------
    dict mapping ticker -> DataFrame, containing only the tickers that
    succeeded.
    """
    results: dict[str, pd.DataFrame] = {}
    for ticker in tickers:
        try:
            results[ticker] = fetch_ohlcv(ticker, interval=interval, period=period)
        except FetchError as e:
            print(f"[data/fetch] skipping {ticker}: {e}")
    return results
