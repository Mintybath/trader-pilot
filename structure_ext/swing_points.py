"""
structure_ext/swing_points.py

Turns structure/swings.py's boolean swing masks into an ordered, labeled
sequence of swing points -- the shared input for trend structure, BoS/CHoCH,
liquidity, trendlines, and every chart pattern.

Labels are the chart-reader's vocabulary:
    HH (higher high) / LH (lower high)   -- each swing high vs. the previous one
    HL (higher low)  / LL (lower low)    -- each swing low vs. the previous one
"""

import pandas as pd

from config import SWING_LOOKAROUND
from structure.swings import find_swing_highs, find_swing_lows


def swing_points(df: pd.DataFrame, lookaround: int = SWING_LOOKAROUND) -> list[dict]:
    """
    All confirmed swing points in `df`, oldest first, each as:
      {"pos": integer row position, "time": ISO timestamp (or str(index)),
       "kind": "high"|"low", "price": float, "label": "HH"|"LH"|"HL"|"LL"|None}
    The first swing of each kind has no predecessor to compare against, so
    its label is None.
    """
    high_mask = find_swing_highs(df["High"], lookaround).to_numpy()
    low_mask = find_swing_lows(df["Low"], lookaround).to_numpy()

    points = []
    for pos in range(len(df)):
        ts = df.index[pos]
        time_str = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)
        if high_mask[pos]:
            points.append({"pos": pos, "time": time_str, "kind": "high", "price": float(df["High"].iloc[pos]), "label": None})
        if low_mask[pos]:
            points.append({"pos": pos, "time": time_str, "kind": "low", "price": float(df["Low"].iloc[pos]), "label": None})

    prev_high = prev_low = None
    for p in points:
        if p["kind"] == "high":
            if prev_high is not None:
                p["label"] = "HH" if p["price"] > prev_high else "LH"
            prev_high = p["price"]
        else:
            if prev_low is not None:
                p["label"] = "HL" if p["price"] > prev_low else "LL"
            prev_low = p["price"]

    return points


def recent_labels(points: list[dict], count: int = 6) -> list[str]:
    """The last `count` swing labels (skipping unlabeled first swings) --
    a compact structure fingerprint like ['HH', 'HL', 'HH', 'HL']."""
    return [p["label"] for p in points if p["label"] is not None][-count:]
