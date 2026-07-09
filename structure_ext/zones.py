"""
structure_ext/zones.py

Supply and demand zones -- price *bands* (not single lines) around
confirmed swing extremes, sized by the swing candle's real body:

  supply zone : around a swing high -- the band from the swing candle's
                body top to its High (where sellers overwhelmed buyers).
  demand zone : around a swing low -- body bottom down to its Low.

A zone is "fresh" until price returns to trade inside it; each return is a
"test". Fresh zones are conventionally stronger -- every test consumes some
of the resting interest that made the level hold. All mechanical.
"""

import pandas as pd

from structure_ext.swing_points import swing_points


def supply_demand_zones(df: pd.DataFrame, points: list[dict] | None = None) -> list[dict]:
    """
    {"type": "supply"|"demand", "top": float, "bottom": float, "pos": row,
     "time": timestamp, "tests": count of later touches, "fresh": tests == 0}
    -- oldest first.
    """
    points = points if points is not None else swing_points(df)
    zones = []

    for p in points:
        pos = p["pos"]
        body_top = float(max(df["Open"].iloc[pos], df["Close"].iloc[pos]))
        body_bottom = float(min(df["Open"].iloc[pos], df["Close"].iloc[pos]))
        after = df.iloc[pos + 1 :]

        if p["kind"] == "high":
            top, bottom = float(df["High"].iloc[pos]), body_top
            tests = int(((after["High"] >= bottom) & (after["Low"] <= top)).sum())
            zones.append({"type": "supply", "top": top, "bottom": bottom, "pos": pos, "time": p["time"], "tests": tests, "fresh": tests == 0})
        else:
            top, bottom = body_bottom, float(df["Low"].iloc[pos])
            tests = int(((after["High"] >= bottom) & (after["Low"] <= top)).sum())
            zones.append({"type": "demand", "top": top, "bottom": bottom, "pos": pos, "time": p["time"], "tests": tests, "fresh": tests == 0})

    return zones
