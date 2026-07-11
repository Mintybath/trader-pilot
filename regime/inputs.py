"""
regime/inputs.py

Pure derivation functions over already-fetched DataFrames/results -- no
network, mirroring indicators_ext/gaps.py and indicators_ext/rel_volume.py's
shape exactly. regime/engine.py is the only file in this package that
fetches; everything here just reads what it's handed.
"""

import pandas as pd

from config import REGIME_OPENING_WINDOW_MINUTES


def vix_level(df: pd.DataFrame | None) -> float | None:
    """Latest daily India VIX close, or None with no usable data."""
    if df is None or df.empty:
        return None
    last = df["Close"].iloc[-1]
    return float(last) if pd.notna(last) else None


def opening_strength(df: pd.DataFrame, interval_minutes: int) -> tuple[float | None, bool]:
    """
    (opening_strength_pct, reversed_through_open) for the latest session in
    an intraday `df`: the % move from session open to the price at the end
    of REGIME_OPENING_WINDOW_MINUTES, and whether price has since traded
    back through that opening window's own range (its low, if the opening
    move was up; its high, if the opening move was down).

    None/False when the session hasn't run long enough yet to have
    completed the opening window -- never guessed from a partial window.
    """
    sessions = sorted(df["session_date"].unique())
    if not sessions:
        return None, False

    today = df[df["session_date"] == sessions[-1]]
    window_candles = max(1, REGIME_OPENING_WINDOW_MINUTES // interval_minutes)
    if len(today) < window_candles:
        return None, False

    window = today.iloc[:window_candles]
    session_open = float(window["Open"].iloc[0])
    window_close = float(window["Close"].iloc[-1])
    if session_open == 0:
        return None, False
    pct = (window_close - session_open) / session_open

    remainder = today.iloc[window_candles:]
    if remainder.empty:
        reversed_through = False
    elif pct > 0:
        window_low = float(window["Low"].min())
        reversed_through = bool((remainder["Low"] <= window_low).any())
    else:
        window_high = float(window["High"].max())
        reversed_through = bool((remainder["High"] >= window_high).any())

    return pct, reversed_through


def universe_breadth(snapshots: list) -> float | None:
    """
    (% of successful snapshots trending up) - (% trending down), in
    [-100, 100] -- TraderPilot's honest, own-universe approximation of
    NSE-wide advance/decline breadth (real exchange-wide breadth has no
    free data source). None when nothing usable came back (e.g. every
    fetch in the universe failed). `snapshots` is a list of
    scanner.snapshot.get_scan_snapshot() results.
    """
    usable = [s for s in snapshots if not s.error]
    if not usable:
        return None
    up = sum(1 for s in usable if s.trend == "uptrend")
    down = sum(1 for s in usable if s.trend == "downtrend")
    return 100.0 * (up - down) / len(usable)
