"""
tests/test_userdata.py

User-data store: schema creation, watchlist CRUD with validation, settings
whitelist enforcement, trade-note vocabulary, and analysis audit dedup.
"""

import pytest

import config
from journal.store import connect, log_signal
from userdata.store import (
    add_ticker,
    add_trade_note,
    ensure_schema,
    get_analysis_history,
    get_settings,
    get_trade_notes,
    get_watchlist,
    record_analysis,
    remove_ticker,
    reorder_watchlist,
    set_settings,
    valid_ticker,
)


@pytest.fixture
def conn():
    c = connect(":memory:")  # journal schema (signals table) + userdata on top
    ensure_schema(c)
    return c


# --- watchlist -----------------------------------------------------------------


def test_watchlist_seeded_from_config(conn):
    assert [w["ticker"] for w in get_watchlist(conn)] == config.WATCHLIST


def test_add_remove_and_reorder(conn):
    add_ticker(conn, "sbin.ns")  # lowercased input is normalized
    tickers = [w["ticker"] for w in get_watchlist(conn)]
    assert "SBIN.NS" in tickers

    reorder_watchlist(conn, list(reversed(tickers)))
    assert [w["ticker"] for w in get_watchlist(conn)] == list(reversed(tickers))

    assert remove_ticker(conn, "SBIN.NS") is True
    assert remove_ticker(conn, "SBIN.NS") is False  # already gone


def test_ticker_format_validation(conn):
    assert valid_ticker("^NSEI") and valid_ticker("TCS.NS") and valid_ticker("M&M.NS")
    for bad in ("", "lower case", "TCS;DROP TABLE", "../etc", "A" * 30):
        assert not valid_ticker(bad.upper() if bad.islower() else bad)
    with pytest.raises(ValueError):
        add_ticker(conn, "not a ticker")


# --- settings -------------------------------------------------------------------


def test_settings_defaults_then_override(conn):
    settings = get_settings(conn)
    assert settings["capital"] == config.DEFAULT_CAPITAL
    assert settings["onboarding_complete"] is False

    updated = set_settings(conn, {"capital": 250_000.0, "onboarding_complete": True})
    assert updated["capital"] == 250_000.0
    assert updated["onboarding_complete"] is True
    # Persisted, not just merged in memory:
    assert get_settings(conn)["capital"] == 250_000.0


def test_settings_reject_unknown_key_and_out_of_range(conn):
    with pytest.raises(ValueError):
        set_settings(conn, {"telemetry": True})
    with pytest.raises(ValueError):
        set_settings(conn, {"risk_pct_per_trade": 0.5})  # 50% risk per trade: no
    with pytest.raises(ValueError):
        set_settings(conn, {"max_open_trades": "three"})


# --- trade notes -----------------------------------------------------------------


def test_trade_note_round_trip_with_tags(conn):
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100, 95, 110, "rules", "why")
    note = add_trade_note(conn, trade_id, note="chased it", mistake_tags=["chased_entry"], emotion="fomo", followed_plan=False, rating=2)
    assert note["mistake_tags"] == ["chased_entry"]

    notes = get_trade_notes(conn, trade_id)
    assert len(notes) == 1
    assert notes[0]["emotion"] == "fomo"
    assert notes[0]["followed_plan"] == 0


def test_trade_note_rejects_bad_input(conn):
    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100, 95, 110, "rules", "why")
    with pytest.raises(ValueError):
        add_trade_note(conn, trade_id, mistake_tags=["yolo"])
    with pytest.raises(ValueError):
        add_trade_note(conn, trade_id, emotion="euphoric")
    with pytest.raises(ValueError):
        add_trade_note(conn, trade_id, rating=6)
    with pytest.raises(ValueError):
        add_trade_note(conn, 99999)  # no such trade


# --- analysis audit -----------------------------------------------------------------


def test_analysis_audit_dedups_per_candle(conn):
    assert record_analysis(conn, "A.NS", "15m", "2024-01-02T10:00:00", "WAIT", 55, {"x": 1}) is True
    assert record_analysis(conn, "A.NS", "15m", "2024-01-02T10:00:00", "BUY", 90, {"x": 2}) is False  # same candle
    assert record_analysis(conn, "A.NS", "15m", "2024-01-02T10:15:00", "BUY", 90, {"x": 2}) is True

    history = get_analysis_history(conn, "A.NS")
    assert len(history) == 2
    assert history[0]["candle_ts"] == "2024-01-02T10:15:00"  # newest first
