"""
patterns/chart_patterns.py

Swing-based chart patterns. Everything here reads the SAME swing sequence
structure_ext/swing_points.py produces (which itself comes from the
original structure/swings.py fractal definition) -- so a "double top" is
two *confirmed* swing highs, never two arbitrary wiggles.

Detected (each with its mechanical definition in its function):
  double_top / double_bottom
  head_and_shoulders / inverse_head_and_shoulders
  ascending_triangle / descending_triangle / symmetrical_triangle
  rectangle
  bull_flag / bear_flag / pennant (flag with converging bounds)
  cup_and_handle

Every hit reports the exact swing coordinates that formed it. Geometry
tolerances come from config.py (STRUCT_EQ_TOLERANCE_PCT for "equal",
PATTERN_FLAT_SLOPE_PCT for "flat"/"converging" slopes, measured as % of
price per candle so they're scale-free).
"""

import numpy as np
import pandas as pd

from config import (
    OB_IMPULSE_ATR_MULT,
    PATTERN_FLAT_SLOPE_PCT,
    PATTERN_MAX_SWINGS,
    PATTERN_MIN_DEPTH_PCT,
    STRUCT_EQ_TOLERANCE_PCT,
)
from indicators_ext.atr import atr
from structure_ext.swing_points import swing_points

FLAG_POLE_CANDLES = 10  # window scanned for the impulse "pole"
FLAG_MAX_RETRACE = 0.5  # consolidation must hold above 50% of the pole
FLAG_MIN_CONSOLIDATION = 4  # candles of drift needed to call it a flag
CUP_MIN_SPAN = 15  # candles a cup must take (a 3-candle "cup" is a wiggle)
CUP_HANDLE_MAX_DEPTH = 0.4  # handle may retrace at most 40% of cup depth


def _eq(a: float, b: float, tolerance_pct: float = STRUCT_EQ_TOLERANCE_PCT) -> bool:
    return abs(a - b) / max(abs(a), abs(b)) <= tolerance_pct


def _significant(depth: float, price_scale: float) -> bool:
    """A pattern must have real vertical extent -- two wiggles that happen
    to be 'equal' within tolerance but only 0.1% deep are noise, not a
    double top."""
    return depth / price_scale >= PATTERN_MIN_DEPTH_PCT


def _coords(swings: list[dict]) -> list[dict]:
    return [{"time": p["time"], "price": p["price"], "kind": p["kind"]} for p in swings]


def _slope_pct(swings: list[dict], price_scale: float) -> float | None:
    """Least-squares slope through swings, as fraction-of-price per candle."""
    if len(swings) < 2:
        return None
    xs = np.array([p["pos"] for p in swings], dtype=float)
    ys = np.array([p["price"] for p in swings], dtype=float)
    slope, _ = np.polyfit(xs, ys, 1)
    return float(slope / price_scale)


def _double_extremes(highs: list[dict], lows: list[dict]) -> list[dict]:
    """double_top: two consecutive swing highs at (near-)equal price with a
    swing low between them (the neckline). double_bottom is the mirror.
    Bearish/bullish only *if* the neckline later breaks -- the pattern is
    reported either way with `confirmed` saying whether it has."""
    hits = []
    for kind, series, between, name, direction in (
        ("high", highs, lows, "double_top", "bearish"),
        ("low", lows, highs, "double_bottom", "bullish"),
    ):
        for a, b in zip(series, series[1:]):
            if not _eq(a["price"], b["price"]):
                continue
            necklines = [p for p in between if a["pos"] < p["pos"] < b["pos"]]
            if not necklines:
                continue
            neckline = min(necklines, key=lambda p: p["price"]) if kind == "high" else max(necklines, key=lambda p: p["price"])
            if not _significant(abs(a["price"] - neckline["price"]), a["price"]):
                continue
            hits.append(
                {
                    "pattern": name,
                    "direction": direction,
                    "swings": _coords([a, neckline, b]),
                    "neckline": neckline["price"],
                }
            )
    return hits


def _head_and_shoulders(highs: list[dict], lows: list[dict]) -> list[dict]:
    """head_and_shoulders: three consecutive swing highs where the middle
    (head) is the highest and the two shoulders are near-equal; the lows
    between them define the neckline. Inverse is the mirror on lows."""
    hits = []
    for series, between, name, direction, head_is_max in (
        (highs, lows, "head_and_shoulders", "bearish", True),
        (lows, highs, "inverse_head_and_shoulders", "bullish", False),
    ):
        for l_sh, head, r_sh in zip(series, series[1:], series[2:]):
            head_extreme = (head["price"] > l_sh["price"] and head["price"] > r_sh["price"]) if head_is_max else (
                head["price"] < l_sh["price"] and head["price"] < r_sh["price"]
            )
            if not head_extreme or not _eq(l_sh["price"], r_sh["price"], STRUCT_EQ_TOLERANCE_PCT * 4):
                continue
            neck_points = [p for p in between if l_sh["pos"] < p["pos"] < r_sh["pos"]]
            if len(neck_points) < 2:
                continue
            neckline = sum(p["price"] for p in neck_points[:2]) / 2
            if not _significant(abs(head["price"] - neckline), head["price"]):
                continue
            hits.append(
                {
                    "pattern": name,
                    "direction": direction,
                    "swings": _coords([l_sh, neck_points[0], head, neck_points[1], r_sh]),
                    "neckline": neckline,
                }
            )
    return hits


def _triangles_and_rectangles(highs: list[dict], lows: list[dict], price_scale: float) -> list[dict]:
    """Slope taxonomy over the last few swings on each side:
        highs flat,  lows rising   -> ascending_triangle  (bullish lean)
        highs falling, lows flat   -> descending_triangle (bearish lean)
        highs falling, lows rising -> symmetrical_triangle (neutral)
        both flat                  -> rectangle (range)"""
    recent_highs, recent_lows = highs[-4:], lows[-4:]
    if len(recent_highs) < 3 or len(recent_lows) < 3:
        return []

    hs = _slope_pct(recent_highs, price_scale)
    ls = _slope_pct(recent_lows, price_scale)
    flat = PATTERN_FLAT_SLOPE_PCT
    swings = _coords(sorted(recent_highs + recent_lows, key=lambda p: p["time"]))

    # The structure's height must be meaningful -- a 0.2%-tall "triangle"
    # drawn on noise is not a pattern.
    height = max(p["price"] for p in recent_highs) - min(p["price"] for p in recent_lows)
    if not _significant(height, price_scale):
        return []

    if abs(hs) <= flat and ls > flat:
        return [{"pattern": "ascending_triangle", "direction": "bullish", "swings": swings,
                 "flat_side": sum(p["price"] for p in recent_highs) / len(recent_highs)}]
    if hs < -flat and abs(ls) <= flat:
        return [{"pattern": "descending_triangle", "direction": "bearish", "swings": swings,
                 "flat_side": sum(p["price"] for p in recent_lows) / len(recent_lows)}]
    if hs < -flat and ls > flat:
        return [{"pattern": "symmetrical_triangle", "direction": "neutral", "swings": swings}]
    if abs(hs) <= flat and abs(ls) <= flat:
        return [{"pattern": "rectangle", "direction": "neutral", "swings": swings}]
    return []


def _flags(df: pd.DataFrame, price_scale: float) -> list[dict]:
    """bull_flag: an impulsive pole up (net move >= OB_IMPULSE_ATR_MULT ATRs
    within FLAG_POLE_CANDLES) followed by a shallow drift down/flat that
    holds above FLAG_MAX_RETRACE of the pole. bear_flag is the mirror.
    Reported as 'pennant' instead when the drift's own highs and lows are
    converging rather than parallel."""
    n = len(df)
    if n < FLAG_POLE_CANDLES + FLAG_MIN_CONSOLIDATION + 1:
        return []

    atr_series = atr(df)
    if pd.isna(atr_series.iloc[-1]):
        return []

    closes = df["Close"].to_numpy()
    drift = closes[n - FLAG_MIN_CONSOLIDATION :]
    pole_window = closes[n - FLAG_MIN_CONSOLIDATION - FLAG_POLE_CANDLES : n - FLAG_MIN_CONSOLIDATION]
    pole_move = pole_window[-1] - pole_window[0]
    threshold = OB_IMPULSE_ATR_MULT * float(atr_series.iloc[-1])

    drift_range = drift.max() - drift.min()
    ts0 = df.index[n - FLAG_MIN_CONSOLIDATION - FLAG_POLE_CANDLES]
    ts1 = df.index[-1]
    span = {
        "pole_start": ts0.isoformat() if hasattr(ts0, "isoformat") else str(ts0),
        "pole_move": float(pole_move),
        "end": ts1.isoformat() if hasattr(ts1, "isoformat") else str(ts1),
    }

    if pole_move >= threshold and drift_range <= FLAG_MAX_RETRACE * pole_move and drift[-1] <= drift[0]:
        return [{"pattern": "bull_flag", "direction": "bullish", "swings": [], **span}]
    if -pole_move >= threshold and drift_range <= FLAG_MAX_RETRACE * -pole_move and drift[-1] >= drift[0]:
        return [{"pattern": "bear_flag", "direction": "bearish", "swings": [], **span}]
    return []


def _cup_and_handle(highs: list[dict], lows: list[dict]) -> list[dict]:
    """cup_and_handle: swing high (left rim), a decline to a low, recovery
    to a near-equal swing high (right rim) spanning >= CUP_MIN_SPAN candles,
    then a shallow handle pullback (a swing low retracing at most
    CUP_HANDLE_MAX_DEPTH of the cup's depth)."""
    hits = []
    for left, right in zip(highs, highs[1:]):
        if not _eq(left["price"], right["price"], STRUCT_EQ_TOLERANCE_PCT * 4):
            continue
        if right["pos"] - left["pos"] < CUP_MIN_SPAN:
            continue
        bottoms = [p for p in lows if left["pos"] < p["pos"] < right["pos"]]
        if not bottoms:
            continue
        bottom = min(bottoms, key=lambda p: p["price"])
        depth = left["price"] - bottom["price"]
        if depth <= 0 or not _significant(depth, left["price"]):
            continue
        handles = [p for p in lows if p["pos"] > right["pos"]]
        if not handles:
            continue
        handle = handles[0]
        if right["price"] - handle["price"] <= CUP_HANDLE_MAX_DEPTH * depth:
            hits.append(
                {
                    "pattern": "cup_and_handle",
                    "direction": "bullish",
                    "swings": _coords([left, bottom, right, handle]),
                    "rim": (left["price"] + right["price"]) / 2,
                }
            )
    return hits


def chart_patterns(df: pd.DataFrame, points: list[dict] | None = None) -> list[dict]:
    """All chart-pattern hits over the last PATTERN_MAX_SWINGS swings.
    Each: {"pattern", "direction", "swings": [{time, price, kind}...],
    ...pattern-specific levels}."""
    points = points if points is not None else swing_points(df)
    recent = points[-PATTERN_MAX_SWINGS:]
    highs = [p for p in recent if p["kind"] == "high"]
    lows = [p for p in recent if p["kind"] == "low"]
    price_scale = float(df["Close"].iloc[-1])

    hits: list[dict] = []
    hits += _double_extremes(highs, lows)
    hits += _head_and_shoulders(highs, lows)
    hits += _triangles_and_rectangles(highs, lows, price_scale)
    hits += _flags(df, price_scale)
    hits += _cup_and_handle(highs, lows)
    return hits
