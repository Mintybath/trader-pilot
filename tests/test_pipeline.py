"""
tests/test_pipeline.py

pipeline.py's orchestration functions (get_ticker_snapshot,
get_index_snapshot) call fetch_ohlcv, which talks to the network -- per
this project's existing testing pattern (see tests/test_fetch.py), that
orchestration is verified live rather than unit tested, while pure logic
gets hand-verified tests. compute_r_multiple is the one piece of pipeline.py
that's pure, deterministic computation, so it's what's covered here.
"""

import pytest

from pipeline import compute_r_multiple


def _closed_trade(signal_type: str, entry: float, original_stop: float, outcome: float) -> dict:
    return {
        "signal_type": signal_type,
        "entry_price": entry,
        "original_stop_price": original_stop,
        "outcome_price": outcome,
    }


def test_buy_hitting_target_scores_positive_r():
    # entry=100, original_stop=95 (R=5), outcome=110 -> gain=10 -> 2.0R
    trade = _closed_trade("BUY", entry=100.0, original_stop=95.0, outcome=110.0)
    assert compute_r_multiple(trade) == pytest.approx(2.0)


def test_buy_hitting_original_stop_scores_exactly_minus_1r():
    trade = _closed_trade("BUY", entry=100.0, original_stop=95.0, outcome=95.0)
    assert compute_r_multiple(trade) == pytest.approx(-1.0)


def test_buy_breakeven_exit_scores_zero():
    trade = _closed_trade("BUY", entry=100.0, original_stop=95.0, outcome=100.0)
    assert compute_r_multiple(trade) == pytest.approx(0.0)


def test_sell_hitting_target_scores_positive_r():
    # entry=100, original_stop=105 (R=5), outcome=90 -> gain=10 -> 2.0R
    trade = _closed_trade("SELL", entry=100.0, original_stop=105.0, outcome=90.0)
    assert compute_r_multiple(trade) == pytest.approx(2.0)


def test_sell_hitting_original_stop_scores_exactly_minus_1r():
    trade = _closed_trade("SELL", entry=100.0, original_stop=105.0, outcome=105.0)
    assert compute_r_multiple(trade) == pytest.approx(-1.0)


def test_open_trade_with_no_outcome_returns_none():
    trade = _closed_trade("BUY", entry=100.0, original_stop=95.0, outcome=None)
    assert compute_r_multiple(trade) is None


def test_zero_initial_risk_returns_none_not_a_crash():
    trade = _closed_trade("BUY", entry=100.0, original_stop=100.0, outcome=110.0)
    assert compute_r_multiple(trade) is None
