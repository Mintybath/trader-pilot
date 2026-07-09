"""
tests/test_patterns.py

Candlestick and chart-pattern detection verified on hand-built fixtures
where the expected pattern is present by construction -- and control
fixtures where it must NOT fire.
"""

import numpy as np
import pandas as pd

from patterns.candlesticks import candlestick_patterns
from patterns.chart_patterns import chart_patterns
from tests.test_structure_ext import zigzag


def _candles(rows):
    df = pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"])
    df["Volume"] = 1000
    df["session_date"] = "2024-01-02"
    return df


def _names(hits):
    return {h["pattern"] for h in hits}


# --- Candlesticks ------------------------------------------------------------


def test_doji_detected_when_body_is_tiny():
    df = _candles([(100, 101, 99, 100.5)] * 3 + [(100, 102, 98, 100.05)])
    assert "doji" in _names(candlestick_patterns(df))


def test_bullish_engulfing():
    df = _candles(
        [
            (102, 103, 101, 102),
            (102, 102.5, 100.8, 101),  # down candle
            (100.9, 103.6, 100.7, 103.5),  # up candle engulfing the prior body
        ]
    )
    hits = candlestick_patterns(df)
    assert "bullish_engulfing" in _names(hits)
    engulf = next(h for h in hits if h["pattern"] == "bullish_engulfing")
    assert engulf["direction"] == "bullish"
    assert engulf["pos"] == 2


def test_hammer_requires_a_prior_decline():
    down_leg = [(106, 106.5, 104.9, 105), (105, 105.5, 103.9, 104), (104, 104.5, 102.9, 103)]
    hammer = [(103, 103.3, 100.0, 103.1)]  # long lower wick, small body at top
    assert "hammer" in _names(candlestick_patterns(_candles(down_leg + hammer)))

    # Same candle after an ADVANCE must not be called a hammer.
    up_leg = [(100, 100.5, 99.4, 100), (100.4, 101.1, 100.0, 101), (101, 102.1, 100.9, 102), (102, 103.1, 101.9, 103)]
    hammer_after_rally = [(103, 103.6, 100.6, 103.4)]
    assert "hammer" not in _names(candlestick_patterns(_candles(up_leg + hammer_after_rally)))


def test_morning_star_reversal():
    df = _candles(
        [
            (110, 110.5, 109.5, 110),
            (110, 110.2, 104.8, 105),  # strong sell-off candle
            (105, 105.4, 104.4, 104.9),  # indecision pause
            (105, 109.6, 104.8, 109.5),  # strong recovery past the midpoint (107.5)
        ]
    )
    assert "morning_star" in _names(candlestick_patterns(df))


def test_three_white_soldiers():
    df = _candles(
        [
            (100, 100.5, 99.5, 100),
            (100, 102.2, 99.9, 102),
            (102, 104.2, 101.9, 104),
            (104, 106.2, 103.9, 106),
        ]
    )
    assert "three_white_soldiers" in _names(candlestick_patterns(df))


# --- Chart patterns -----------------------------------------------------------


def test_double_top_with_neckline():
    df = zigzag([100, 105, 101, 105.05, 100])
    hits = chart_patterns(df)
    assert "double_top" in _names(hits)
    dt = next(h for h in hits if h["pattern"] == "double_top")
    assert dt["direction"] == "bearish"
    assert abs(dt["neckline"] - (101 - 0.05)) < 0.01  # the between-swing Low
    assert len(dt["swings"]) == 3  # top, neckline low, top -- with coordinates


def test_double_bottom():
    df = zigzag([105, 100, 104, 99.98, 105])
    hits = chart_patterns(df)
    assert "double_bottom" in _names(hits)
    assert next(h for h in hits if h["pattern"] == "double_bottom")["direction"] == "bullish"


def test_head_and_shoulders():
    df = zigzag([100, 105, 100.5, 110, 100.7, 105.1, 99])
    hits = chart_patterns(df)
    assert "head_and_shoulders" in _names(hits)
    hs = next(h for h in hits if h["pattern"] == "head_and_shoulders")
    assert hs["direction"] == "bearish"
    assert len(hs["swings"]) == 5  # shoulder, neck, head, neck, shoulder


def test_inverse_head_and_shoulders():
    df = zigzag([110, 105, 109.5, 100, 109.3, 105.1, 111])
    assert "inverse_head_and_shoulders" in _names(chart_patterns(df))


def test_ascending_triangle_flat_highs_rising_lows():
    df = zigzag([100, 110, 104, 110.05, 106, 109.95, 108, 109])
    hits = chart_patterns(df)
    assert "ascending_triangle" in _names(hits)
    tri = next(h for h in hits if h["pattern"] == "ascending_triangle")
    assert tri["direction"] == "bullish"
    assert abs(tri["flat_side"] - 110) < 0.2


def test_descending_triangle():
    df = zigzag([110, 100, 106, 100.05, 104, 99.95, 102, 101])
    assert "descending_triangle" in _names(chart_patterns(df))


def test_symmetrical_triangle_converging_swings():
    df = zigzag([100, 110, 101, 108.5, 102.5, 107, 104, 105.5])
    assert "symmetrical_triangle" in _names(chart_patterns(df))


def test_rectangle_flat_both_sides():
    df = zigzag([100, 110, 100.05, 109.95, 99.95, 110.02, 100.02, 105])
    assert "rectangle" in _names(chart_patterns(df))


def test_bull_flag_pole_then_shallow_drift():
    closes = [100.0] * 15 + list(np.linspace(100, 120, 10)) + [119.5, 119.2, 119.0, 118.8]
    closes = pd.Series(closes)
    df = pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + 0.3,
            "Low": closes - 0.3,
            "Close": closes,
            "Volume": [1000] * len(closes),
            "session_date": ["2024-01-02"] * len(closes),
        }
    )
    hits = chart_patterns(df)
    assert "bull_flag" in _names(hits)
    flag = next(h for h in hits if h["pattern"] == "bull_flag")
    assert flag["direction"] == "bullish"
    assert flag["pole_move"] > 0


def test_no_bull_flag_when_retrace_is_deep():
    # Same pole but the "flag" gives back most of the move.
    closes = [100.0] * 15 + list(np.linspace(100, 120, 10)) + [116, 112, 108, 105]
    closes = pd.Series(closes)
    df = pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + 0.3,
            "Low": closes - 0.3,
            "Close": closes,
            "Volume": [1000] * len(closes),
            "session_date": ["2024-01-02"] * len(closes),
        }
    )
    assert "bull_flag" not in _names(chart_patterns(df))


def test_cup_and_handle():
    df = zigzag([105, 110, 107, 103, 100, 103, 107, 110.2, 107.8, 109])
    hits = chart_patterns(df)
    assert "cup_and_handle" in _names(hits)
    cup = next(h for h in hits if h["pattern"] == "cup_and_handle")
    assert cup["direction"] == "bullish"
    assert len(cup["swings"]) == 4  # rim, bottom, rim, handle


def test_trendless_noise_reports_no_reversal_patterns():
    rng = np.random.default_rng(11)
    # Sub-significance wiggle: total drift ~0.2% of price, well under
    # PATTERN_MIN_DEPTH_PCT -- structure this shallow must never be called
    # a pattern, whatever shape it happens to wiggle into.
    closes = pd.Series(100 + rng.normal(0, 0.02, 60).cumsum())
    df = pd.DataFrame(
        {
            "Open": closes.shift(1).fillna(closes.iloc[0]),
            "High": closes + 0.02,
            "Low": closes - 0.02,
            "Close": closes,
            "Volume": [1000] * 60,
            "session_date": ["2024-01-02"] * 60,
        }
    )
    names = _names(chart_patterns(df))
    assert "head_and_shoulders" not in names
    assert "bull_flag" not in names and "bear_flag" not in names
