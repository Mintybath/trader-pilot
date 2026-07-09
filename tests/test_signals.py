"""
tests/test_signals.py

Rule engine tests use small, fully synthetic 2-row DataFrames with
hand-picked indicator values -- no live data or randomness needed, since
the rules are deterministic boolean logic over already-computed indicators.
Each test states exactly which conditions should be true/false and why.
"""

import pandas as pd
import pytest

from signals.rules import evaluate


def _rows(prev: dict, curr: dict):
    """Build the 2-row DataFrame `evaluate()` expects from two dicts of
    column values (previous candle, current candle)."""
    return pd.DataFrame([prev, curr])


def test_buy_fires_when_all_four_conditions_hold():
    prev = {"rsi": 50, "Close": 99, "vwap": 99, "macd_line": 0, "signal_line": 0, "vol_ratio": 1.0}
    curr = {"rsi": 60, "Close": 105, "vwap": 100, "macd_line": 2, "signal_line": 1, "vol_ratio": 1.5}

    result = evaluate(_rows(prev, curr))

    assert result.signal == "BUY"
    assert result.buy_conditions == {
        "rsi_cross_up": True,   # 50 <= 55 -> 60 > 55: fresh cross
        "above_vwap": True,     # 105 > 100
        "volume_elevated": True,  # 1.5 > 1.2
        "macd_bullish": True,   # 2 > 1
    }


def test_sell_fires_when_all_four_conditions_hold():
    prev = {"rsi": 46, "Close": 100, "vwap": 100, "macd_line": 0, "signal_line": 0, "vol_ratio": 1.0}
    curr = {"rsi": 40, "Close": 95, "vwap": 100, "macd_line": -2, "signal_line": -1, "vol_ratio": 1.5}

    result = evaluate(_rows(prev, curr))

    assert result.signal == "SELL"
    assert result.sell_conditions == {
        "rsi_cross_down": True,  # 46 >= 45 -> 40 < 45: fresh cross
        "below_vwap": True,      # 95 < 100
        "volume_elevated": True,  # 1.5 > 1.2
        "macd_bearish": True,    # -2 < -1
    }


def test_wait_when_rsi_bullish_but_price_below_vwap():
    # RSI crosses up (bullish) but price is below VWAP (bearish) --
    # contradictory signals, should not fire either way.
    prev = {"rsi": 50, "Close": 100, "vwap": 100, "macd_line": 0, "signal_line": 0, "vol_ratio": 1.0}
    curr = {"rsi": 60, "Close": 95, "vwap": 100, "macd_line": 2, "signal_line": 1, "vol_ratio": 1.5}

    result = evaluate(_rows(prev, curr))

    assert result.signal == "WAIT"
    assert result.buy_conditions == {
        "rsi_cross_up": True,
        "above_vwap": False,     # the condition that killed the BUY
        "volume_elevated": True,
        "macd_bullish": True,
    }
    assert result.sell_conditions["below_vwap"] is True
    assert result.sell_conditions["rsi_cross_down"] is False  # RSI moved up, not down


def test_rsi_cross_requires_a_fresh_cross_not_already_above_threshold():
    # RSI was already above 55 last candle (60) and stays above (65) --
    # that's sustained momentum, not a fresh cross, so rsi_cross_up must be
    # False even though current RSI clears the threshold.
    prev = {"rsi": 60, "Close": 105, "vwap": 100, "macd_line": 2, "signal_line": 1, "vol_ratio": 1.5}
    curr = {"rsi": 65, "Close": 106, "vwap": 100, "macd_line": 2.2, "signal_line": 1, "vol_ratio": 1.5}

    result = evaluate(_rows(prev, curr))

    assert result.buy_conditions["rsi_cross_up"] is False
    assert result.signal == "WAIT"


def test_rsi_cross_boundary_is_inclusive_on_previous_candle():
    # Previous RSI sitting exactly at the threshold (55) still counts as
    # "at or below" -> a move to 56 this candle is a valid fresh cross.
    prev = {"rsi": 55, "Close": 99, "vwap": 99, "macd_line": 0, "signal_line": 0, "vol_ratio": 1.0}
    curr = {"rsi": 56, "Close": 105, "vwap": 100, "macd_line": 2, "signal_line": 1, "vol_ratio": 1.5}

    result = evaluate(_rows(prev, curr))

    assert result.buy_conditions["rsi_cross_up"] is True


def test_volume_exactly_at_multiplier_does_not_count_as_elevated():
    # vol_ratio == VOLUME_SPIKE_MULTIPLIER (1.2) exactly -- the condition is
    # strictly ">" so this should not count as elevated, and the otherwise
    # all-bullish candle should end up WAIT, not BUY.
    prev = {"rsi": 50, "Close": 99, "vwap": 99, "macd_line": 0, "signal_line": 0, "vol_ratio": 1.0}
    curr = {"rsi": 60, "Close": 105, "vwap": 100, "macd_line": 2, "signal_line": 1, "vol_ratio": 1.2}

    result = evaluate(_rows(prev, curr))

    assert result.buy_conditions["volume_elevated"] is False
    assert result.signal == "WAIT"


def test_evaluate_requires_at_least_two_rows():
    single_row = pd.DataFrame(
        [{"rsi": 60, "Close": 105, "vwap": 100, "macd_line": 2, "signal_line": 1, "vol_ratio": 1.5}]
    )
    with pytest.raises(ValueError):
        evaluate(single_row)
