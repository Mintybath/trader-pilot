"""
tests/test_journal.py

Uses an in-memory SQLite database (":memory:") so these tests never touch
disk, and small hand-built DataFrames for the stop/target evaluator so the
"which candle hit first" logic can be checked exactly.
"""

import pandas as pd
import pytest

from journal.evaluator import evaluate_open_trades
from journal.store import (
    connect,
    get_all_trades,
    get_open_trades,
    get_trade_events,
    log_signal,
    signal_already_logged,
    update_outcome,
)
from journal.stop_target import compute_stop_target
from signals.explain import GlossaryTracker

# ---------------------------------------------------------------------------
# store.py
# ---------------------------------------------------------------------------


def test_connect_creates_signals_table():
    conn = connect(":memory:")
    tables = [row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    assert "signals" in tables


def test_log_signal_and_get_open_trades_round_trip():
    conn = connect(":memory:")
    trade_id = log_signal(
        conn,
        timestamp="2024-01-02T10:00:00",
        ticker="RELIANCE.NS",
        signal_type="BUY",
        entry_price=100.0,
        stop_price=98.0,
        target_price=105.0,
        rule_fired="rsi_cross_up,above_vwap,volume_elevated,macd_bullish",
        explanation="test explanation",
    )

    open_trades = get_open_trades(conn, ticker="RELIANCE.NS")

    assert trade_id == 1
    assert len(open_trades) == 1
    trade = open_trades[0]
    assert trade["ticker"] == "RELIANCE.NS"
    assert trade["signal_type"] == "BUY"
    assert trade["entry_price"] == 100.0
    assert trade["status"] == "OPEN"
    assert trade["outcome_price"] is None


def test_update_outcome_removes_trade_from_open_list():
    conn = connect(":memory:")
    id_a = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 98.0, 105.0, "rules", "explanation")
    log_signal(conn, "2024-01-02T10:15:00", "A.NS", "BUY", 101.0, 99.0, 106.0, "rules", "explanation")

    update_outcome(conn, id_a, "HIT_TARGET", "2024-01-02T11:00:00", 105.0)

    open_trades = get_open_trades(conn, ticker="A.NS")
    all_trades = get_all_trades(conn, ticker="A.NS")

    assert len(open_trades) == 1  # only the still-open second trade
    assert len(all_trades) == 2  # both trades still exist in history
    closed = next(t for t in all_trades if t["id"] == id_a)
    assert closed["status"] == "HIT_TARGET"
    assert closed["outcome_price"] == 105.0


def test_signal_already_logged_detects_duplicate_candle():
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 98.0, 105.0, "rules", "explanation")

    assert signal_already_logged(conn, "A.NS", "2024-01-02T10:00:00") is True
    assert signal_already_logged(conn, "A.NS", "2024-01-02T10:15:00") is False  # different candle
    assert signal_already_logged(conn, "B.NS", "2024-01-02T10:00:00") is False  # different ticker


# ---------------------------------------------------------------------------
# stop_target.py
# ---------------------------------------------------------------------------


def test_compute_stop_target_buy_uses_nearest_levels():
    # support=95 -> stop = 95 * (1 - 0.001) = 94.905
    # resistance=110 -> target = 110 (no buffer on the target itself)
    levels = {"support": [95.0, 90.0], "resistance": [110.0, 115.0]}

    result = compute_stop_target("BUY", entry_price=100.0, levels=levels)

    assert result["stop"] == pytest.approx(94.905, abs=1e-6)
    assert result["target"] == 110.0
    assert result["used_fallback"] is False


def test_compute_stop_target_sell_uses_nearest_levels():
    # resistance=110 -> stop = 110 * (1 + 0.001) = 110.11
    # support=95 -> target = 95 (no buffer on the target itself)
    levels = {"support": [95.0, 90.0], "resistance": [110.0, 115.0]}

    result = compute_stop_target("SELL", entry_price=100.0, levels=levels)

    assert result["stop"] == pytest.approx(110.11, abs=1e-6)
    assert result["target"] == 95.0
    assert result["used_fallback"] is False


def test_compute_stop_target_falls_back_when_no_levels():
    # No levels at all -> fixed 0.5% stop / 1.0% target from config.
    levels = {"support": [], "resistance": []}

    result = compute_stop_target("BUY", entry_price=100.0, levels=levels)

    assert result["used_fallback"] is True
    assert result["stop"] == pytest.approx(100.0 * 0.995, abs=1e-6)
    assert result["target"] == pytest.approx(100.0 * 1.01, abs=1e-6)
    assert "fallback" in result["note"].lower() or "fixed" in result["note"].lower()


def test_compute_stop_target_rejects_invalid_signal_type():
    with pytest.raises(ValueError):
        compute_stop_target("HOLD", entry_price=100.0, levels={"support": [], "resistance": []})


# ---------------------------------------------------------------------------
# evaluator.py
# ---------------------------------------------------------------------------
#
# evaluate_open_trades() now returns (closed, actions): closed trades as
# before, plus any in-trade management actions (breakeven moves, scale-outs)
# applied during the walk. A glossary is required since actions get their
# explanation text via signals/explain.py's explain_trade_action().


def _candles(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows).set_index("timestamp")
    df.index = pd.to_datetime(df.index)
    return df


def test_evaluator_closes_trade_when_target_hit():
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 105.0, "rules", "explanation")

    df = _candles(
        [
            {"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 102, "Low": 99, "Close": 101, "Volume": 1000},
            {"timestamp": "2024-01-02T10:30:00", "Open": 101, "High": 106, "Low": 100, "Close": 105, "Volume": 1200},
        ]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert len(closed) == 1
    assert closed[0]["status"] == "HIT_TARGET"
    assert closed[0]["outcome_price"] == 105.0
    assert get_open_trades(conn, "A.NS") == []


def test_evaluator_closes_trade_when_stop_hit():
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 105.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 101, "Low": 94, "Close": 96, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed[0]["status"] == "HIT_STOP"
    assert closed[0]["outcome_price"] == 95.0


def test_evaluator_leaves_trade_open_when_neither_touched():
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 105.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 102, "Low": 99, "Close": 101, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed == []
    assert actions == []
    assert len(get_open_trades(conn, "A.NS")) == 1


def test_evaluator_prefers_stop_when_both_touched_in_same_candle():
    # A single wide candle whose range covers both stop (95) and target
    # (105) -- OHLC data alone can't tell us which was touched first
    # within the candle, so the conservative assumption (stop first) wins.
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 105.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 107, "Low": 93, "Close": 100, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed[0]["status"] == "HIT_STOP"


def test_evaluator_prefers_stop_when_both_touched_in_same_candle_for_sell_trade():
    # Mirror of the BUY case above: for a SELL, stop is ABOVE entry (105)
    # and target is BELOW entry (95). A candle whose range covers both
    # (High >= 105 and Low <= 95) is ambiguous from OHLC alone -- the same
    # conservative assumption (stop first) must apply here too, not just
    # for BUY trades, since a SELL's stop is equally its "this trade went
    # wrong" price.
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "SELL", 100.0, 105.0, 95.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 107, "Low": 93, "Close": 100, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed[0]["status"] == "HIT_STOP"
    assert closed[0]["outcome_price"] == 105.0


def test_evaluator_handles_sell_trades_as_mirror():
    # SELL: stop is above entry (105), target is below entry (95).
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "SELL", 100.0, 105.0, 95.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 101, "Low": 94, "Close": 95, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed[0]["status"] == "HIT_TARGET"
    assert closed[0]["outcome_price"] == 95.0


def test_evaluator_ignores_candles_at_or_before_entry_timestamp():
    # A candle at (or before) the exact entry timestamp shouldn't count --
    # only candles strictly after entry represent "what happened since".
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 105.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:00:00", "Open": 100, "High": 110, "Low": 90, "Close": 100, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed == []


# ---------------------------------------------------------------------------
# evaluator.py + trade_manager.py integration (Phase 4: in-trade management)
# ---------------------------------------------------------------------------


def test_evaluator_moves_stop_to_breakeven_and_logs_event():
    # entry=100, stop=95 (R=5), target=200 (far away, so scale-out's
    # separate threshold can't also fire and muddy this test).
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 200.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 105, "Low": 101, "Close": 104, "Volume": 1000}]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed == []  # trade still open, just managed
    assert len(actions) == 1
    assert actions[0]["action"] == "MOVE_STOP_TO_BREAKEVEN"
    assert actions[0]["explanation"] != ""

    open_trade = get_open_trades(conn, "A.NS")[0]
    assert open_trade["stop_price"] == 100.0  # live stop moved to entry
    assert open_trade["original_stop_price"] == 95.0  # original preserved

    events = get_trade_events(conn, trade_id)
    assert len(events) == 1
    assert events[0]["event_type"] == "MOVE_STOP_TO_BREAKEVEN"


def test_evaluator_breakeven_move_turns_a_would_be_loss_into_a_scratch():
    # THE key interleaving test: without in-trade management, a pullback
    # below the original stop (95) would close this trade at a loss. Here,
    # an earlier candle has already moved the stop to breakeven (100)
    # before the pullback candle arrives -- so the same pullback should
    # close the trade at breakeven (100), not at a loss.
    conn = connect(":memory:")
    log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 200.0, "rules", "explanation")

    df = _candles(
        [
            # candle 1: moves 5 in favor (1R) -> triggers breakeven, stop -> 100
            {"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 105, "Low": 101, "Close": 104, "Volume": 1000},
            # candle 2: drops to 90 -- well below the ORIGINAL stop (95),
            # which would have been a straightforward loss under the old
            # single-pass evaluator.
            {"timestamp": "2024-01-02T10:30:00", "Open": 104, "High": 104, "Low": 90, "Close": 92, "Volume": 1000},
        ]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert len(actions) == 1 and actions[0]["action"] == "MOVE_STOP_TO_BREAKEVEN"
    assert len(closed) == 1
    assert closed[0]["status"] == "HIT_STOP"
    # The critical assertion: exits at the breakeven price (100 == entry),
    # not at the original stop (95) and not at the candle's actual low (90).
    assert closed[0]["outcome_price"] == 100.0


def test_evaluator_scale_out_fires_after_breakeven_and_leaves_trade_open():
    # entry=100, stop=95 (R=5), target=115 (distance=15). 1R (5) is reached
    # before 50% of the distance to target (7.5), so breakeven and
    # scale-out trigger on two separate candles, in that order.
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 115.0, "rules", "explanation")

    df = _candles(
        [
            # candle 1: excursion=5 -> 1.0R -> breakeven (pct_to_target=5/15=0.33, not enough to scale out yet)
            {"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 105, "Low": 101, "Close": 104, "Volume": 1000},
            # candle 2: best_favorable now 108 -> pct_to_target=8/15=0.53 -> scale-out
            {"timestamp": "2024-01-02T10:30:00", "Open": 104, "High": 108, "Low": 102, "Close": 107, "Volume": 1000},
        ]
    )

    closed, actions = evaluate_open_trades(conn, "A.NS", df, GlossaryTracker())

    assert closed == []  # target (115) never reached -- trade stays open
    assert [a["action"] for a in actions] == ["MOVE_STOP_TO_BREAKEVEN", "SCALE_OUT"]

    events = get_trade_events(conn, trade_id)
    assert [e["event_type"] for e in events] == ["MOVE_STOP_TO_BREAKEVEN", "SCALE_OUT"]
    assert events[1]["position_pct"] == 50.0
    assert events[1]["price"] == 107  # candle 2's Close


def test_evaluator_is_idempotent_on_repeat_calls_over_the_same_candles():
    # Re-running the report over data that hasn't changed (no new candle
    # closed yet) must not re-trigger or re-log an action that already
    # fired -- the same guarantee signal_already_logged provides for entry
    # signals, now applied to in-trade management actions.
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 200.0, "rules", "explanation")

    df = _candles(
        [{"timestamp": "2024-01-02T10:15:00", "Open": 100, "High": 105, "Low": 101, "Close": 104, "Volume": 1000}]
    )

    glossary = GlossaryTracker()
    first_closed, first_actions = evaluate_open_trades(conn, "A.NS", df, glossary)
    second_closed, second_actions = evaluate_open_trades(conn, "A.NS", df, glossary)

    assert len(first_actions) == 1
    assert second_actions == []  # nothing new happened -- no duplicate action
    assert len(get_trade_events(conn, trade_id)) == 1  # still just the one event row
