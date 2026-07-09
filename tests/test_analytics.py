"""
tests/test_analytics.py

Analytics math against hand-computed values. Trades are minimal dicts with
the fields analytics/ actually reads (status, r_multiple, timestamps,
ticker, signal_type, rule_fired, id).
"""

import pytest

from analytics.breakdown import by_mistake_tag, by_rule_condition, by_ticker
from analytics.calendar import daily_calendar
from analytics.equity import equity_curve, r_distribution
from analytics.metrics import max_drawdown_r, streaks, summary


def _trade(id, r, ticker="A.NS", when="2024-01-02T10:00:00", signal="BUY", rules="rsi_cross_up,above_vwap"):
    return {
        "id": id,
        "ticker": ticker,
        "status": "HIT_TARGET" if r > 0 else "HIT_STOP",
        "r_multiple": r,
        "timestamp": when,
        "outcome_timestamp": when,
        "signal_type": signal,
        "rule_fired": rules,
    }


TRADES = [
    _trade(1, +2.0, when="2024-01-02T10:00:00"),
    _trade(2, -1.0, when="2024-01-02T14:00:00"),
    _trade(3, +1.0, ticker="B.NS", when="2024-01-03T10:00:00"),
    _trade(4, -1.0, ticker="B.NS", when="2024-01-04T10:00:00"),
    _trade(5, -1.0, when="2024-01-04T11:00:00"),
]


def test_summary_hand_computed():
    s = summary(TRADES)
    assert s["closed"] == 5
    assert s["wins"] == 2 and s["losses"] == 3
    assert s["win_rate"] == pytest.approx(0.4)
    assert s["net_r"] == pytest.approx(0.0)
    assert s["profit_factor"] == pytest.approx(3.0 / 3.0)
    assert s["avg_win_r"] == pytest.approx(1.5)
    assert s["avg_loss_r"] == pytest.approx(-1.0)
    assert s["sharpe_per_trade"] is None  # < 20 closed trades: honestly absent
    assert s["max_loss_streak"] == 2
    assert s["current_streak"] == -2


def test_open_trades_excluded():
    trades = TRADES + [{**_trade(9, 0.0), "status": "OPEN", "r_multiple": None}]
    s = summary(trades)
    assert s["closed"] == 5
    assert s["open"] == 1


def test_max_drawdown_peak_to_trough():
    # cum: 2, 1, 2, 1, 0 -> worst fall from peak 2 to 0 = -2
    assert max_drawdown_r([2.0, -1.0, 1.0, -1.0, -1.0]) == pytest.approx(-2.0)
    assert max_drawdown_r([]) is None


def test_streaks():
    s = streaks([1, 1, 1, -1, -1, 1])
    assert s == {"max_win_streak": 3, "max_loss_streak": 2, "current_streak": 1}


def test_equity_curve_is_running_total_in_outcome_order():
    curve = equity_curve(TRADES)
    assert [p["cum_r"] for p in curve] == [2.0, 1.0, 2.0, 1.0, 0.0]
    assert curve[0]["timestamp"] == "2024-01-02T10:00:00"


def test_r_distribution_zero_aligned_bins():
    bins = r_distribution(TRADES, bin_width=1.0)
    by_range = {(b["bin_low"], b["bin_high"]): b["count"] for b in bins}
    assert by_range[(-1.0, 0.0)] == 3
    assert by_range[(1.0, 2.0)] == 2  # r=1.0, plus r=2.0 (top edge is inclusive in the last bin)
    # No bin straddles zero:
    assert all(not (b["bin_low"] < 0 < b["bin_high"]) for b in bins)


def test_daily_calendar_groups_by_outcome_day():
    days = {d["date"]: d for d in daily_calendar(TRADES)}
    assert days["2024-01-02"]["trades"] == 2
    assert days["2024-01-02"]["net_r"] == pytest.approx(1.0)
    assert days["2024-01-04"]["losses"] == 2


def test_breakdown_by_ticker_and_rule():
    tickers = {b["key"]: b for b in by_ticker(TRADES)}
    assert tickers["A.NS"]["net_r"] == pytest.approx(0.0)
    assert tickers["B.NS"]["net_r"] == pytest.approx(0.0)

    rules = {b["key"]: b for b in by_rule_condition(TRADES)}
    assert rules["rsi_cross_up"]["trades"] == 5  # every trade carried it


def test_mistake_analysis_slices_by_tag():
    notes = [
        {"trade_id": 2, "mistake_tags": ["chased_entry"]},
        {"trade_id": 5, "mistake_tags": ["chased_entry", "revenge_trade"]},
    ]
    rows = {b["key"]: b for b in by_mistake_tag(TRADES, notes)}
    assert rows["chased_entry"]["trades"] == 2
    assert rows["chased_entry"]["net_r"] == pytest.approx(-2.0)
    assert rows["(no mistakes tagged)"]["trades"] == 3
