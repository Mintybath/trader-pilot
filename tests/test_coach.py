"""
tests/test_coach.py

analytics/coach.py -- the Personal Coach. Synthetic trade/note fixtures
matching tests/test_analytics.py's own dict shape, no network.
"""

import pytest

from analytics.coach import counter_trend_rate, mistake_trend, top_coaching_insight


def _trade(id, r, ticker="A.NS", when="2024-01-02T10:00:00", signal="BUY", trend_at_entry=None):
    return {
        "id": id,
        "ticker": ticker,
        "status": "HIT_TARGET" if r > 0 else "HIT_STOP",
        "r_multiple": r,
        "timestamp": when,
        "outcome_timestamp": when,
        "signal_type": signal,
        "rule_fired": "rsi_cross_up",
        "trend_at_entry": trend_at_entry,
    }


def _note(trade_id, tags):
    return {"trade_id": trade_id, "mistake_tags": tags}


# --- counter_trend_rate -------------------------------------------------------------


def test_no_eligible_trades_when_none_carry_trend_at_entry():
    trades = [_trade(1, +1.0), _trade(2, -1.0)]  # trend_at_entry defaults to None
    result = counter_trend_rate(trades)
    assert result["eligible_trades"] == 0
    assert result["counter_trend_trades"] == 0
    assert "nothing to analyze" in result["note"].lower()


def test_buy_against_downtrend_counts_as_counter_trend():
    trades = [_trade(1, -1.0, signal="BUY", trend_at_entry="downtrend")]
    result = counter_trend_rate(trades)
    assert result["eligible_trades"] == 1
    assert result["counter_trend_trades"] == 1
    assert result["counter_trend_net_r"] == -1.0


def test_sell_against_uptrend_counts_as_counter_trend():
    trades = [_trade(1, -2.0, signal="SELL", trend_at_entry="uptrend")]
    result = counter_trend_rate(trades)
    assert result["counter_trend_trades"] == 1
    assert result["counter_trend_net_r"] == -2.0


def test_buy_with_uptrend_is_with_trend_not_counter_trend():
    trades = [_trade(1, +2.0, signal="BUY", trend_at_entry="uptrend")]
    result = counter_trend_rate(trades)
    assert result["counter_trend_trades"] == 0
    assert result["with_trend_net_r"] == 2.0


def test_range_entry_is_neither_counter_nor_with_trend():
    trades = [_trade(1, +1.0, signal="BUY", trend_at_entry="range")]
    result = counter_trend_rate(trades)
    assert result["eligible_trades"] == 1
    assert result["counter_trend_trades"] == 0
    assert result["with_trend_net_r"] == 0  # not counted as with-trend either


def test_mixed_trades_split_correctly_and_net_r_sums():
    trades = [
        _trade(1, -1.0, signal="BUY", trend_at_entry="downtrend"),  # counter
        _trade(2, -0.5, signal="BUY", trend_at_entry="downtrend"),  # counter
        _trade(3, +2.0, signal="BUY", trend_at_entry="uptrend"),  # with-trend
    ]
    result = counter_trend_rate(trades)
    assert result["eligible_trades"] == 3
    assert result["counter_trend_trades"] == 2
    assert result["counter_trend_net_r"] == -1.5
    assert result["with_trend_net_r"] == 2.0
    assert "2 of your last 3" in result["note"]


def test_trades_without_recorded_outcome_are_excluded():
    # An OPEN trade has no r_multiple -- closed_trades() must exclude it.
    trades = [
        _trade(1, -1.0, signal="BUY", trend_at_entry="downtrend"),
        {**_trade(2, 0.0, signal="BUY", trend_at_entry="downtrend"), "status": "OPEN", "r_multiple": None},
    ]
    result = counter_trend_rate(trades)
    assert result["eligible_trades"] == 1


# --- mistake_trend ------------------------------------------------------------------


def test_mistake_trend_reports_none_when_too_few_trades_to_compare():
    trades = [_trade(1, -1.0)]
    notes = [_note(1, ["chased_entry"])]
    result = mistake_trend(trades, notes)
    assert len(result) == 1
    assert result[0]["tag"] == "chased_entry"
    assert result[0]["trend"] is None  # no prior window to compare against


def test_mistake_trend_detects_improving_pattern():
    # Prior 10 trades tagged chased_entry average -1R; most recent 10 average +0.5R.
    trades = []
    for i in range(10):
        trades.append(_trade(i, -1.0, when=f"2024-01-{i + 1:02d}T10:00:00"))
    for i in range(10, 20):
        trades.append(_trade(i, 0.5, when=f"2024-02-{i - 9:02d}T10:00:00"))
    notes = [_note(t["id"], ["chased_entry"]) for t in trades]

    result = mistake_trend(trades, notes)
    entry = next(r for r in result if r["tag"] == "chased_entry")
    assert entry["total_trades"] == 20
    assert entry["prior_avg_r"] == pytest.approx(-1.0)
    assert entry["recent_avg_r"] == pytest.approx(0.5)
    assert entry["trend"] == "improving"


def test_mistake_trend_detects_worsening_pattern():
    trades = []
    for i in range(10):
        trades.append(_trade(i, 1.0, when=f"2024-01-{i + 1:02d}T10:00:00"))
    for i in range(10, 20):
        trades.append(_trade(i, -0.5, when=f"2024-02-{i - 9:02d}T10:00:00"))
    notes = [_note(t["id"], ["oversized"]) for t in trades]

    result = mistake_trend(trades, notes)
    entry = next(r for r in result if r["tag"] == "oversized")
    assert entry["trend"] == "worsening"


def test_mistake_trend_only_covers_tagged_trades():
    trades = [_trade(1, -1.0), _trade(2, +1.0)]
    notes = [_note(1, ["chased_entry"])]  # trade 2 untagged
    result = mistake_trend(trades, notes)
    assert len(result) == 1
    assert result[0]["total_trades"] == 1


# --- top_coaching_insight ------------------------------------------------------------


def test_top_insight_is_none_when_nothing_costs_r():
    trades = [_trade(1, +1.0, trend_at_entry="uptrend")]
    notes = []
    assert top_coaching_insight(trades, notes) is None


def test_top_insight_picks_the_most_costly_pattern():
    trades = [
        _trade(1, -3.0, signal="BUY", trend_at_entry="downtrend"),  # counter-trend, -3R total
        _trade(2, -0.2, signal="BUY", trend_at_entry="uptrend"),  # tagged mistake, -0.2R
    ]
    notes = [_note(2, ["chased_entry"])]
    insight = top_coaching_insight(trades, notes)
    assert insight["pattern"] == "Counter-trend entries"
    assert insight["net_r_impact"] == -3.0


def test_top_insight_prefers_mistake_tag_when_more_costly_than_counter_trend():
    trades = [
        _trade(1, -0.1, signal="BUY", trend_at_entry="downtrend"),  # counter-trend, small cost
        _trade(2, -5.0, signal="BUY", trend_at_entry="uptrend"),  # tagged mistake, big cost
    ]
    notes = [_note(2, ["revenge_trade"])]
    insight = top_coaching_insight(trades, notes)
    assert insight["pattern"] == "revenge_trade"
    assert insight["net_r_impact"] == -5.0
