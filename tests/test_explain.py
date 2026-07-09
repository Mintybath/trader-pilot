"""
tests/test_explain.py

Since explain() produces prose, these tests check structure and content
(the right facts and numbers show up, the glossary tapers off as designed)
rather than matching exact wording.
"""

from journal.trade_manager import TradeAction
from signals.explain import GLOSSARY, GlossaryTracker, explain, explain_trade_action
from signals.rules import RuleResult

BUY_VALUES = {
    "close": 105.0,
    "vwap": 100.0,
    "rsi": 60.0,
    "rsi_prev": 50.0,
    "macd_line": 2.0,
    "signal_line": 1.0,
    "vol_ratio": 1.5,
}

BUY_RESULT = RuleResult(
    signal="BUY",
    buy_conditions={
        "rsi_cross_up": True,
        "above_vwap": True,
        "volume_elevated": True,
        "macd_bullish": True,
    },
    sell_conditions={
        "rsi_cross_down": False,
        "below_vwap": False,
        "volume_elevated": True,
        "macd_bearish": False,
    },
    values=BUY_VALUES,
)

WAIT_RESULT = RuleResult(
    signal="WAIT",
    buy_conditions={
        "rsi_cross_up": True,
        "above_vwap": False,
        "volume_elevated": True,
        "macd_bullish": True,
    },
    sell_conditions={
        "rsi_cross_down": False,
        "below_vwap": True,
        "volume_elevated": True,
        "macd_bearish": False,
    },
    values=BUY_VALUES,
)


def _levels():
    return {"support": [98.0, 95.0], "resistance": [110.0, 115.0]}


def test_glossary_tracker_explains_first_n_times_then_stops():
    tracker = GlossaryTracker(max_full_explanations=2)

    first = tracker.describe("rsi")
    second = tracker.describe("rsi")
    third = tracker.describe("rsi")

    assert first == GLOSSARY["rsi"]
    assert second == GLOSSARY["rsi"]
    assert third == ""  # third mention: no repeated definition


def test_glossary_tracker_tracks_terms_independently():
    tracker = GlossaryTracker(max_full_explanations=1)

    assert tracker.describe("rsi") == GLOSSARY["rsi"]
    assert tracker.describe("vwap") == GLOSSARY["vwap"]  # different term, still fresh
    assert tracker.describe("rsi") == ""  # rsi already used its one explanation


def test_buy_explanation_contains_signal_and_key_numbers():
    tracker = GlossaryTracker()
    text = explain("RELIANCE.NS", BUY_RESULT, "uptrend", _levels(), tracker)

    assert "RELIANCE.NS -> BUY" in text
    assert "60.0" in text  # current RSI
    assert "50.0" in text  # previous RSI
    assert "105.00" in text  # close
    assert "100.00" in text  # vwap
    assert "1.50x" in text  # volume ratio
    assert "98.00" in text and "95.00" in text  # support
    assert "110.00" in text and "115.00" in text  # resistance
    assert GLOSSARY["rsi"] in text  # first mention -> full definition present


def test_glossary_definitions_taper_off_across_multiple_tickers():
    # Simulate a multi-ticker report sharing one tracker: by the 3rd ticker,
    # RSI's definition (max_full_explanations default = 2) should no longer
    # be repeated.
    tracker = GlossaryTracker()
    explain("TICKER_A", BUY_RESULT, "uptrend", _levels(), tracker)
    explain("TICKER_B", BUY_RESULT, "uptrend", _levels(), tracker)
    third_text = explain("TICKER_C", BUY_RESULT, "uptrend", _levels(), tracker)

    assert GLOSSARY["rsi"] not in third_text


def test_wait_explanation_covers_both_buy_and_sell_cases():
    tracker = GlossaryTracker()
    text = explain("INFY.NS", WAIT_RESULT, "range", _levels(), tracker)

    assert "INFY.NS -> WAIT" in text
    assert "Bullish (BUY) case" in text
    assert "Bearish (SELL) case" in text
    # The condition that killed the BUY (price not above VWAP) should be
    # stated as such, not silently omitted.
    assert "is not above VWAP" in text
    assert "is below VWAP" in text


def test_wait_result_signal_string_is_wait():
    assert WAIT_RESULT.signal == "WAIT"


def test_wait_explanation_shows_each_term_once_not_twice():
    # A WAIT explanation mentions RSI (etc.) once in the BUY case and again
    # in the SELL case -- it should only spend the glossary's per-term
    # budget once per ticker, not twice, otherwise a single WAIT ticker
    # would exhaust definitions before any other ticker in the report gets
    # a turn.
    tracker = GlossaryTracker(max_full_explanations=1)
    text = explain("INFY.NS", WAIT_RESULT, "range", _levels(), tracker)

    assert text.count(GLOSSARY["rsi"]) == 1
    # and the budget should still be available for the next ticker
    next_text = explain("HDFCBANK.NS", BUY_RESULT, "range", _levels(), tracker)
    assert GLOSSARY["rsi"] not in next_text  # budget of 1 already spent on INFY.NS above


def test_insufficient_data_trend_produces_readable_text_not_a_crash():
    tracker = GlossaryTracker()
    text = explain("NEWLISTING.NS", BUY_RESULT, "insufficient_data", _levels(), tracker)

    assert "not enough price history" in text


def test_explain_trade_action_breakeven_contains_key_numbers():
    tracker = GlossaryTracker()
    action = TradeAction(
        action="MOVE_STOP_TO_BREAKEVEN",
        price=100.0,
        values={"excursion_r": 1.0, "pct_to_target": 0.5, "favorable_excursion": 5.0, "best_favorable_price": 105.0, "initial_r": 5.0},
    )

    text = explain_trade_action("RELIANCE.NS", action, tracker)

    assert "RELIANCE.NS" in text
    assert "100.00" in text  # new stop price
    assert "1.00R" in text  # excursion_r
    assert GLOSSARY["r_multiple"] in text  # first mention -> full definition


def test_explain_trade_action_scale_out_contains_key_numbers():
    tracker = GlossaryTracker()
    action = TradeAction(
        action="SCALE_OUT",
        price=104.0,
        values={"excursion_r": 1.0, "pct_to_target": 0.5, "favorable_excursion": 5.0, "best_favorable_price": 105.0, "initial_r": 5.0},
    )

    text = explain_trade_action("RELIANCE.NS", action, tracker)

    assert "RELIANCE.NS" in text
    assert "104.00" in text  # scale-out price
    assert "50%" in text  # pct_to_target as a percentage


def test_explain_trade_action_returns_empty_string_for_hold_and_full_exit():
    tracker = GlossaryTracker()
    hold = TradeAction(action="HOLD", price=None, values={})
    full_exit = TradeAction(action="FULL_EXIT", price=95.0, values={"hit_stop": True, "hit_target": False})

    assert explain_trade_action("RELIANCE.NS", hold, tracker) == ""
    assert explain_trade_action("RELIANCE.NS", full_exit, tracker) == ""


def test_explain_trade_action_glossary_tapers_off_like_entry_explanations():
    tracker = GlossaryTracker()
    action = TradeAction(action="MOVE_STOP_TO_BREAKEVEN", price=100.0, values={"excursion_r": 1.0})

    first = explain_trade_action("A.NS", action, tracker)
    second = explain_trade_action("B.NS", action, tracker)
    third = explain_trade_action("C.NS", action, tracker)

    assert GLOSSARY["r_multiple"] in first
    assert GLOSSARY["r_multiple"] in second
    assert GLOSSARY["r_multiple"] not in third
