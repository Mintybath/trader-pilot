"""
indicators_ext/pivots.py

Classic floor-trader pivot points -- computed once per session from the
*previous* session's high/low/close, then fixed for the whole day. Widely
watched intraday reference levels: P (the pivot), R1-R3 above, S1-S3 below.
Because so many participants watch the same formula, price often reacts at
these levels regardless of whether the math "means" anything.

Uses the session_date column data/fetch.py attaches (the same one
indicators/vwap.py resets on), so "previous session" is exchange-calendar
correct rather than naive-24-hours.
"""

import pandas as pd


def pivot_points(df: pd.DataFrame) -> dict | None:
    """
    Pivot levels for the *latest* session in `df`, from the prior session's
    range. Returns {"pivot", "r1", "r2", "r3", "s1", "s2", "s3",
    "based_on_session"} or None when df holds fewer than 2 sessions.
    """
    sessions = sorted(df["session_date"].unique())
    if len(sessions) < 2:
        return None

    prev = df[df["session_date"] == sessions[-2]]
    high, low, close = float(prev["High"].max()), float(prev["Low"].min()), float(prev["Close"].iloc[-1])

    pivot = (high + low + close) / 3
    return {
        "pivot": pivot,
        "r1": 2 * pivot - low,
        "s1": 2 * pivot - high,
        "r2": pivot + (high - low),
        "s2": pivot - (high - low),
        "r3": high + 2 * (pivot - low),
        "s3": low - 2 * (high - pivot),
        "based_on_session": str(sessions[-2]),
    }
