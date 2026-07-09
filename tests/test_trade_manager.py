"""
tests/test_trade_manager.py

Hand-verified threshold tests for journal/trade_manager.decide(), written
and run before this logic is wired into cli.py or the evaluator's
chronological walk (same standard as signals/rules.py's test suite).

Shared example, unless a test overrides it:
    BUY, entry=100, original_stop=95 (R = 5), target=110 (distance = 10)
"""

import pytest

from journal.trade_manager import decide

BUY_TRADE = {
    "signal_type": "BUY",
    "entry_price": 100.0,
    "stop_price": 95.0,
    "original_stop_price": 95.0,
    "target_price": 110.0,
}


def test_holds_when_below_both_thresholds():
    # best_favorable_price=102 -> excursion=2, excursion_r=2/5=0.4 (<1.0),
    # pct_to_target=2/10=0.2 (<0.5) -- neither threshold met.
    candle = {"High": 102, "Low": 101, "Close": 101.5}

    result = decide(BUY_TRADE, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=102)

    assert result.action == "HOLD"
    assert result.price is None
    assert result.values["excursion_r"] == pytest.approx(0.4)
    assert result.values["pct_to_target"] == pytest.approx(0.2)


def test_moves_to_breakeven_at_exactly_1r():
    # best_favorable_price=105 -> excursion=5, excursion_r=5/5=1.0 (meets
    # the >=1.0 threshold exactly). Note pct_to_target is ALSO exactly 0.5
    # here (5/10) -- this deliberately overlaps with the scale-out
    # threshold to prove breakeven takes priority (see the priority test
    # below).
    candle = {"High": 105, "Low": 99, "Close": 104}

    result = decide(BUY_TRADE, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=105)

    assert result.action == "MOVE_STOP_TO_BREAKEVEN"
    assert result.price == 100.0  # new stop = entry price
    assert result.values["excursion_r"] == pytest.approx(1.0)


def test_does_not_rebreakeven_if_already_flagged():
    candle = {"High": 108, "Low": 99, "Close": 106}

    result = decide(BUY_TRADE, already_breakeven=True, already_scaled_out=False, candle=candle, best_favorable_price=108)

    assert result.action != "MOVE_STOP_TO_BREAKEVEN"


def test_scales_out_at_50_pct_to_target_once_breakeven_already_flagged():
    # best_favorable_price=105 -> pct_to_target=5/10=0.5 (meets threshold).
    # already_breakeven=True this time, so breakeven is skipped and
    # scale-out should fire instead.
    candle = {"High": 105, "Low": 99, "Close": 104}

    result = decide(BUY_TRADE, already_breakeven=True, already_scaled_out=False, candle=candle, best_favorable_price=105)

    assert result.action == "SCALE_OUT"
    assert result.price == 104  # candle's Close
    assert result.values["pct_to_target"] == pytest.approx(0.5)


def test_does_not_rescale_out_if_already_flagged():
    candle = {"High": 108, "Low": 99, "Close": 106}

    result = decide(BUY_TRADE, already_breakeven=True, already_scaled_out=True, candle=candle, best_favorable_price=108)

    assert result.action == "HOLD"


def test_breakeven_takes_priority_over_scale_out_when_both_thresholds_met_same_candle():
    # Same candle as test_moves_to_breakeven_at_exactly_1r, where both
    # thresholds are met simultaneously (excursion_r=1.0 AND
    # pct_to_target=0.5) -- with neither event logged yet, breakeven must
    # win, never scale-out, on this candle.
    candle = {"High": 105, "Low": 99, "Close": 104}

    result = decide(BUY_TRADE, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=105)

    assert result.action == "MOVE_STOP_TO_BREAKEVEN"


def test_full_exit_takes_priority_over_breakeven_and_scale_out():
    # Candle hits the target outright (High=110) -- even though this would
    # also clear both the breakeven and scale-out thresholds, a trade
    # that's closing has nothing left to manage.
    candle = {"High": 110, "Low": 108, "Close": 110}

    result = decide(BUY_TRADE, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=110)

    assert result.action == "FULL_EXIT"
    assert result.price == 110.0
    assert result.values == {"hit_stop": False, "hit_target": True}


def test_full_exit_prefers_stop_when_both_touched_same_candle():
    # Mirrors the existing conservative tie-break in the original
    # stop/target evaluator: if a candle touches both, assume stop first.
    candle = {"High": 111, "Low": 94, "Close": 100}

    result = decide(BUY_TRADE, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=111)

    assert result.action == "FULL_EXIT"
    assert result.price == 95.0  # live stop, not target
    assert result.values["hit_stop"] is True


def test_full_exit_uses_live_stop_not_original_after_breakeven_move():
    # If the stop has already moved to breakeven (live stop_price=100,
    # different from original_stop_price=95), a pullback to the ORIGINAL
    # stop level (95) should NOT trigger a full exit -- only a pullback to
    # the CURRENT live stop should.
    trade = {**BUY_TRADE, "stop_price": 100.0}  # already at breakeven
    # Low dips to 98: below the live (breakeven) stop of 100, but still
    # above the original stop of 95.
    candle = {"High": 101, "Low": 98, "Close": 99}

    result = decide(trade, already_breakeven=True, already_scaled_out=False, candle=candle, best_favorable_price=101)

    assert result.action == "FULL_EXIT"
    assert result.price == 100.0  # exits at the LIVE (breakeven) stop, not 95


def test_sell_trade_mirrors_buy_logic():
    # SELL: entry=100, original_stop=105 (R=5, above entry), target=90
    # (distance=10, below entry). Favorable direction is DOWN, so
    # best_favorable_price is the lowest Low reached.
    sell_trade = {
        "signal_type": "SELL",
        "entry_price": 100.0,
        "stop_price": 105.0,
        "original_stop_price": 105.0,
        "target_price": 90.0,
    }
    # best_favorable_price=95 -> excursion = 100-95=5, excursion_r=5/5=1.0
    candle = {"High": 101, "Low": 95, "Close": 96}

    result = decide(sell_trade, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=95)

    assert result.action == "MOVE_STOP_TO_BREAKEVEN"
    assert result.price == 100.0
    assert result.values["excursion_r"] == pytest.approx(1.0)


def test_scale_out_price_is_a_native_python_float_not_numpy():
    # Regression test: candle values pulled from a pandas DataFrame can be
    # numpy scalars. sqlite3 doesn't recognize numpy types and silently
    # stores them as raw BLOB bytes instead of a number -- SCALE_OUT's
    # price (candle["Close"]) must be normalized to a native float before
    # it's returned, so it's always safe to write straight to the journal.
    import numpy as np

    candle = {"High": 105, "Low": 99, "Close": np.float64(104.0)}

    result = decide(BUY_TRADE, already_breakeven=True, already_scaled_out=False, candle=candle, best_favorable_price=105)

    assert result.action == "SCALE_OUT"
    assert type(result.price) is float


def test_zero_initial_risk_does_not_divide_by_zero():
    # Degenerate case: entry == original_stop (initial_r=0). Should not
    # crash, and excursion_r should safely read as 0.0 rather than raise.
    trade = {**BUY_TRADE, "original_stop_price": 100.0}  # same as entry_price
    candle = {"High": 103, "Low": 99, "Close": 102}

    result = decide(trade, already_breakeven=False, already_scaled_out=False, candle=candle, best_favorable_price=103)

    assert result.values["excursion_r"] == 0.0
