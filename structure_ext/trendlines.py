"""
structure_ext/trendlines.py

Trendlines and channels, fitted -- not drawn by feel -- with a least-squares
line through recent swing lows (support line) and swing highs (resistance
line). If the two lines are near-parallel the pair is reported as a
channel; if they converge/diverge that's the raw material chart_patterns.py
uses to call triangles and wedges.

Lines are returned as two endpoints in (row position, price) space so the
chart can draw exactly what the math fitted.
"""

import numpy as np
import pandas as pd

from config import PATTERN_FLAT_SLOPE_PCT
from structure_ext.swing_points import swing_points

MIN_SWINGS_FOR_LINE = 2
RECENT_SWINGS_USED = 5


def _fit_line(swings: list[dict], end_pos: int) -> dict | None:
    """Least-squares price = slope * pos + intercept through the last
    RECENT_SWINGS_USED swings; endpoints from first fitted swing to end_pos."""
    used = swings[-RECENT_SWINGS_USED:]
    if len(used) < MIN_SWINGS_FOR_LINE:
        return None

    xs = np.array([p["pos"] for p in used], dtype=float)
    ys = np.array([p["price"] for p in used], dtype=float)
    slope, intercept = np.polyfit(xs, ys, 1)

    # Fit quality: mean absolute residual as a fraction of price. A "line"
    # nobody's swings actually sit on is not a trendline.
    residual_pct = float(np.mean(np.abs(ys - (slope * xs + intercept))) / ys.mean())

    x0 = int(xs[0])
    return {
        "slope": float(slope),
        "start": {"pos": x0, "price": float(slope * x0 + intercept)},
        "end": {"pos": end_pos, "price": float(slope * end_pos + intercept)},
        "touches": len(used),
        "residual_pct": residual_pct,
    }


def trendlines(df: pd.DataFrame, points: list[dict] | None = None) -> dict:
    """
    {"support": line-dict|None (through swing lows),
     "resistance": line-dict|None (through swing highs),
     "channel": {"direction": "rising"|"falling"|"flat"}|None -- present
     only when both lines exist and are near-parallel}
    """
    points = points if points is not None else swing_points(df)
    end_pos = len(df) - 1

    support = _fit_line([p for p in points if p["kind"] == "low"], end_pos)
    resistance = _fit_line([p for p in points if p["kind"] == "high"], end_pos)

    channel = None
    if support and resistance:
        price_scale = df["Close"].iloc[-1]
        # Slopes as %-of-price per candle, so "parallel" is scale-free.
        s_pct = support["slope"] / price_scale
        r_pct = resistance["slope"] / price_scale
        if abs(s_pct - r_pct) <= PATTERN_FLAT_SLOPE_PCT:
            mean_slope = (s_pct + r_pct) / 2
            if mean_slope > PATTERN_FLAT_SLOPE_PCT / 2:
                direction = "rising"
            elif mean_slope < -PATTERN_FLAT_SLOPE_PCT / 2:
                direction = "falling"
            else:
                direction = "flat"
            channel = {"direction": direction}

    return {"support": support, "resistance": resistance, "channel": channel}
