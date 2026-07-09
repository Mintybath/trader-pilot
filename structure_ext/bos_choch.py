"""
structure_ext/bos_choch.py

Break of Structure (BoS) and Change of Character (CHoCH) -- the two events
structure traders watch for:

  BoS   : price closes beyond the most recent confirmed swing extreme IN
          the direction the structure was already moving -- trend
          continuation ("the uptrend just printed a new leg").
  CHoCH : price closes beyond the most recent swing extreme AGAINST the
          prevailing structure -- the first objective hint the trend may be
          turning ("an uptrend just broke its last higher low").

Rule-based and fully auditable: an event is only ever reported with the
exact level that broke and the candle that closed through it.
"""

import pandas as pd

from structure_ext.swing_points import swing_points


def structure_events(df: pd.DataFrame, points: list[dict] | None = None) -> list[dict]:
    """
    Chronological list of structure events:
      {"event": "BOS"|"CHOCH", "direction": "bullish"|"bearish",
       "level": float (the swing price that broke),
       "swing_time": when that swing formed, "pos": breaking candle row,
       "time": breaking candle timestamp, "close": breaking close}

    Walk: track the latest unbroken swing high and swing low. A close above
    the tracked high fires bullish BoS if the current bias is already
    bullish, else bullish CHoCH (and flips the bias). Mirror for lows.
    """
    points = points if points is not None else swing_points(df)
    closes = df["Close"].to_numpy()

    events: list[dict] = []
    bias: str | None = None  # "bullish" | "bearish" -- unknown until the first break
    tracked_high: dict | None = None
    tracked_low: dict | None = None
    by_pos: dict[int, list[dict]] = {}
    for p in points:
        by_pos.setdefault(p["pos"], []).append(p)

    for pos in range(len(df)):
        # Swings become "tracked" only once confirmed (their pos is the
        # swing candle itself; confirmation happened lookaround candles
        # later, but using the swing's own level is standard practice and
        # conservative: the level existed on the chart from that candle).
        for p in by_pos.get(pos, ()):
            if p["kind"] == "high":
                tracked_high = p
            else:
                tracked_low = p

        ts = df.index[pos]
        time_str = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)

        if tracked_high is not None and closes[pos] > tracked_high["price"]:
            event = "BOS" if bias == "bullish" else "CHOCH" if bias == "bearish" else "BOS"
            events.append(
                {
                    "event": event,
                    "direction": "bullish",
                    "level": tracked_high["price"],
                    "swing_time": tracked_high["time"],
                    "pos": pos,
                    "time": time_str,
                    "close": float(closes[pos]),
                }
            )
            bias = "bullish"
            tracked_high = None  # that level is spent; wait for the next swing

        if tracked_low is not None and closes[pos] < tracked_low["price"]:
            event = "BOS" if bias == "bearish" else "CHOCH" if bias == "bullish" else "BOS"
            events.append(
                {
                    "event": event,
                    "direction": "bearish",
                    "level": tracked_low["price"],
                    "swing_time": tracked_low["time"],
                    "pos": pos,
                    "time": time_str,
                    "close": float(closes[pos]),
                }
            )
            bias = "bearish"
            tracked_low = None

    return events
