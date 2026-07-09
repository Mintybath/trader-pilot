"""
indicators_ext/gaps.py

Session-gap analysis: did the latest session open away from the previous
session's close, by how much, and has the gap been filled (price traded
back to the prior close) yet? Gaps matter intraday because unfilled gaps
often act as magnets/level, and a large gap changes what "normal" movement
looks like for the rest of the day.

Uses the session_date column data/fetch.py attaches, same as pivots.py.
"""

import pandas as pd


def gap_analysis(df: pd.DataFrame) -> dict | None:
    """
    For the latest session: {"gap_pct", "gap_direction" (up/down/none),
    "prev_close", "session_open", "filled"} -- or None with fewer than 2
    sessions of data. "Filled" = price has traded back through the previous
    session's close at some point in the current session.
    """
    sessions = sorted(df["session_date"].unique())
    if len(sessions) < 2:
        return None

    prev = df[df["session_date"] == sessions[-2]]
    today = df[df["session_date"] == sessions[-1]]

    prev_close = float(prev["Close"].iloc[-1])
    session_open = float(today["Open"].iloc[0])
    gap_pct = (session_open - prev_close) / prev_close

    if gap_pct > 0:
        direction, filled = "up", bool((today["Low"] <= prev_close).any())
    elif gap_pct < 0:
        direction, filled = "down", bool((today["High"] >= prev_close).any())
    else:
        direction, filled = "none", True

    return {
        "gap_pct": gap_pct,
        "gap_direction": direction,
        "prev_close": prev_close,
        "session_open": session_open,
        "filled": filled,
    }
