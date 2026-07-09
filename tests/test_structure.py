"""
tests/test_structure.py

Uses small synthetic zigzag price paths where the peaks and troughs are
picked by hand, so the expected swing points, trend, and support/resistance
levels are known in advance rather than just "whatever the code outputs".
"""

import pandas as pd
import pytest

from structure.levels import nearest_levels
from structure.swings import classify_trend, find_swing_highs, find_swing_lows


def _make_df(path: list[float]) -> pd.DataFrame:
    """Build a High/Low DataFrame from a single zigzag price path, with a
    constant +/-1 spread -- keeps High >= Low at every row like real
    candles, while making the underlying turning points easy to pick by
    hand (a peak/trough in `path` is a peak/trough in both High and Low)."""
    return pd.DataFrame({"High": [p + 1 for p in path], "Low": [p - 1 for p in path]})


# Hand-designed zigzag: rises to a peak at idx2, falls to a trough at idx5,
# rises to a peak at idx7, falls to a trough at idx10, rises to a peak at
# idx12, falls off at the end. Turning points chosen so the *later* peak
# (idx12=17) is higher than the earlier one (idx7=13), and the *later*
# trough (idx10=9) is higher than the earlier one (idx5=7) -- i.e. a clean
# uptrend by the higher-highs/higher-lows definition.
UPTREND_PATH = [10, 12, 15, 12, 9, 7, 10, 13, 11, 10, 9, 13, 17, 14, 11]


def test_find_swing_highs_matches_hand_picked_peaks():
    df = _make_df(UPTREND_PATH)
    result = find_swing_highs(df["High"], lookaround=2)

    # Peaks were placed at indices 2, 7, 12 -- everywhere else should be False.
    expected_true = {2, 7, 12}
    actual_true = set(result[result].index)
    assert actual_true == expected_true


def test_find_swing_lows_matches_hand_picked_troughs():
    df = _make_df(UPTREND_PATH)
    result = find_swing_lows(df["Low"], lookaround=2)

    # Troughs were placed at indices 5, 10.
    expected_true = {5, 10}
    actual_true = set(result[result].index)
    assert actual_true == expected_true


def test_classify_trend_detects_uptrend():
    # Swing highs (High = path+1): idx2=16, idx7=14, idx12=18 -> last two
    # (14 -> 18) are a higher high.
    # Swing lows (Low = path-1): idx5=6, idx10=8 -> higher low.
    df = _make_df(UPTREND_PATH)
    assert classify_trend(df, lookaround=2) == "uptrend"


def test_classify_trend_detects_downtrend():
    # Mirror zigzag: peaks decreasing (9 -> 7 -> 6), troughs decreasing
    # (3 -> 1), i.e. lower highs and lower lows throughout.
    path = [5, 8, 4, 6, 2, 5, 1]
    df = _make_df(path)
    # lookaround=1 here (shorter series): swing highs at idx1(9),3(7),5(6);
    # swing lows at idx2(3),4(1).
    assert classify_trend(df, lookaround=1) == "downtrend"


def test_classify_trend_detects_range_on_mixed_signal():
    # Same swing highs as the uptrend case (higher high: 14 -> 18), but the
    # swing lows are overridden to make a LOWER low (6 -> 3) instead --
    # mixed signal, should not be called a trend either way.
    df = _make_df(UPTREND_PATH)
    # Override just the Low column, keeping the same swing-high structure.
    df["Low"] = [9, 11, 14, 11, 8, 6, 9, 12, 10, 7, 3, 12, 16, 13, 10]

    assert classify_trend(df, lookaround=2) == "range"


def test_classify_trend_insufficient_data_on_short_series():
    # Only 3 rows with lookaround=2 -- not enough neighbors to confirm a
    # single swing point, let alone two on each side.
    df = _make_df([10, 11, 9])
    assert classify_trend(df, lookaround=2) == "insufficient_data"


def test_nearest_levels_picks_closest_on_each_side():
    # Swing highs (resistance candidates): 16, 14, 18 (at idx 2, 7, 12).
    # Swing lows (support candidates): 6, 8 (at idx 5, 10).
    # current_price = 15 sits between them:
    #   resistance candidates > 15: {16, 18} -> nearest first: [16, 18]
    #   support candidates < 15: {6, 8}      -> nearest first: [8, 6]
    df = _make_df(UPTREND_PATH)

    result = nearest_levels(df, current_price=15, lookaround=2, count=2)

    assert result["resistance"] == [16, 18]
    assert result["support"] == [8, 6]


def test_nearest_levels_respects_count():
    df = _make_df(UPTREND_PATH)
    result = nearest_levels(df, current_price=15, lookaround=2, count=1)

    assert result["resistance"] == [16]
    assert result["support"] == [8]
