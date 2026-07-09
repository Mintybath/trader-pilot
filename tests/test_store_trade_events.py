"""
tests/test_store_trade_events.py

Covers the trade-manager-related additions to journal/store.py: the
original_stop_price migration for pre-existing databases, and the
trade_events audit-log functions (log/get/exists) that
journal/trade_manager.py's idempotency guard relies on.
"""

import sqlite3

from journal.store import (
    connect,
    get_trade_events,
    log_signal,
    log_trade_event,
    trade_event_exists,
    update_stop_price,
)


def test_new_signal_has_original_stop_price_equal_to_stop_price():
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")

    row = conn.execute("SELECT stop_price, original_stop_price FROM signals WHERE id = ?", (trade_id,)).fetchone()

    assert row["stop_price"] == 95.0
    assert row["original_stop_price"] == 95.0


def test_update_stop_price_moves_live_stop_but_not_original():
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")

    update_stop_price(conn, trade_id, 100.0)  # move to breakeven

    row = conn.execute("SELECT stop_price, original_stop_price FROM signals WHERE id = ?", (trade_id,)).fetchone()
    assert row["stop_price"] == 100.0
    assert row["original_stop_price"] == 95.0  # untouched -- still the real initial risk


def test_migration_backfills_original_stop_price_for_pre_existing_rows():
    # Simulate a database created before the trade manager existed: a
    # `signals` table without the original_stop_price column at all, with a
    # row already in it. connect() should detect the missing column, add
    # it, and backfill it from stop_price.
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            ticker TEXT NOT NULL,
            signal_type TEXT NOT NULL,
            entry_price REAL NOT NULL,
            stop_price REAL NOT NULL,
            target_price REAL NOT NULL,
            rule_fired TEXT NOT NULL,
            explanation TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            outcome_timestamp TEXT,
            outcome_price REAL
        )
        """
    )
    conn.execute(
        "INSERT INTO signals (timestamp, ticker, signal_type, entry_price, stop_price, target_price, rule_fired, explanation) "
        "VALUES ('2024-01-02T10:00:00', 'OLD.NS', 'BUY', 100.0, 95.0, 110.0, 'rules', 'pre-migration row')"
    )
    conn.commit()

    from journal.store import _migrate_add_original_stop_price

    _migrate_add_original_stop_price(conn)
    conn.commit()

    row = conn.execute("SELECT stop_price, original_stop_price FROM signals WHERE ticker = 'OLD.NS'").fetchone()
    assert row["original_stop_price"] == 95.0  # backfilled from stop_price


def test_log_and_get_trade_events_round_trip():
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")

    log_trade_event(conn, trade_id, "MOVE_STOP_TO_BREAKEVEN", "2024-01-02T10:15:00", 100.0, None, "moved to breakeven")
    log_trade_event(conn, trade_id, "SCALE_OUT", "2024-01-02T10:30:00", 105.0, 50.0, "scaled out half")

    events = get_trade_events(conn, trade_id)

    assert len(events) == 2
    assert events[0]["event_type"] == "MOVE_STOP_TO_BREAKEVEN"
    assert events[0]["position_pct"] is None
    assert events[1]["event_type"] == "SCALE_OUT"
    assert events[1]["position_pct"] == 50.0


def test_trade_event_exists_is_false_until_logged_then_true():
    conn = connect(":memory:")
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")

    assert trade_event_exists(conn, trade_id, "MOVE_STOP_TO_BREAKEVEN") is False

    log_trade_event(conn, trade_id, "MOVE_STOP_TO_BREAKEVEN", "2024-01-02T10:15:00", 100.0, None, "moved to breakeven")

    assert trade_event_exists(conn, trade_id, "MOVE_STOP_TO_BREAKEVEN") is True
    assert trade_event_exists(conn, trade_id, "SCALE_OUT") is False  # different event type, still false


def test_trade_event_exists_is_scoped_to_one_trade():
    conn = connect(":memory:")
    trade_a = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")
    trade_b = log_signal(conn, "2024-01-02T10:00:00", "B.NS", "BUY", 50.0, 48.0, 55.0, "rules", "explanation")

    log_trade_event(conn, trade_a, "MOVE_STOP_TO_BREAKEVEN", "2024-01-02T10:15:00", 100.0, None, "explanation")

    assert trade_event_exists(conn, trade_a, "MOVE_STOP_TO_BREAKEVEN") is True
    assert trade_event_exists(conn, trade_b, "MOVE_STOP_TO_BREAKEVEN") is False
