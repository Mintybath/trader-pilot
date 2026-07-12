"""
tests/test_pipeline_risk_gate.py

pipeline._risk_gate_block_reason() -- the real, hard enforcement of the
daily-loss and max-open-trades limits on the one path that ever journals a
signal. Tested directly against a real in-memory database using the
existing journal.store/userdata.store functions (no mocking of the
gate's own DB queries), with zero network dependency -- get_ticker_snapshot()
itself is not unit tested here, matching this project's established
convention (see tests/test_pipeline.py's docstring): the network-touching
orchestration is verified live, while this extracted, pure-relative-to-
network gate logic gets hand-verified tests.
"""

from datetime import date, timedelta

import pytest

from journal.store import connect, get_all_trades, log_signal, update_outcome
from pipeline import _risk_gate_block_reason
from userdata.store import ensure_schema, set_settings


@pytest.fixture
def conn():
    c = connect(":memory:", check_same_thread=False)
    ensure_schema(c)
    return c


def _log_and_close(conn, ticker, outcome_price, entry=100.0, stop=95.0, when=None):
    """Logs a BUY signal and immediately closes it at `outcome_price`,
    with its outcome timestamp on `when` (defaults to today)."""
    when = when or date.today().isoformat()
    trade_id = log_signal(
        conn,
        timestamp=f"{when}T10:00:00",
        ticker=ticker,
        signal_type="BUY",
        entry_price=entry,
        stop_price=stop,
        target_price=110.0,
        rule_fired="rsi_cross_up",
        explanation="test fixture",
    )
    update_outcome(conn, trade_id, status="HIT_STOP" if outcome_price <= entry else "HIT_TARGET",
                    outcome_timestamp=f"{when}T11:00:00", outcome_price=outcome_price)
    return trade_id


def _log_open(conn, ticker):
    return log_signal(
        conn,
        timestamp=date.today().isoformat() + "T10:00:00",
        ticker=ticker,
        signal_type="BUY",
        entry_price=100.0,
        stop_price=95.0,
        target_price=110.0,
        rule_fired="rsi_cross_up",
        explanation="test fixture",
    )


# --- clean state: nothing blocks -------------------------------------------------


def test_no_trades_at_all_is_never_blocked(conn):
    assert _risk_gate_block_reason(conn) is None


def test_normal_non_breached_state_is_not_blocked(conn):
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01, "max_open_trades": 3})
    _log_and_close(conn, "A.NS", outcome_price=95.0)  # one -1R loss today, well under the 3% limit
    _log_open(conn, "B.NS")  # one open trade, well under the limit of 3
    assert _risk_gate_block_reason(conn) is None


# --- daily loss limit --------------------------------------------------------------


def test_daily_loss_limit_blocks_new_signals(conn):
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01})
    # 3 full -1R losses today at 1% risk each = 3% realized loss, at the limit.
    for i in range(3):
        _log_and_close(conn, f"L{i}.NS", outcome_price=95.0)  # hits the -1R stop exactly

    reason = _risk_gate_block_reason(conn)
    assert reason is not None
    assert "daily loss" in reason.lower()


def test_daily_loss_below_limit_does_not_block(conn):
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01})
    for i in range(2):  # only 2% realized loss -- below the 3% limit
        _log_and_close(conn, f"L{i}.NS", outcome_price=95.0)
    assert _risk_gate_block_reason(conn) is None


def test_losses_from_a_prior_day_do_not_count_toward_todays_limit(conn):
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01})
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    for i in range(5):  # would easily breach if counted, but they're from yesterday
        _log_and_close(conn, f"Y{i}.NS", outcome_price=95.0, when=yesterday)
    assert _risk_gate_block_reason(conn) is None


def test_winning_trades_today_do_not_count_as_loss(conn):
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01})
    for i in range(5):  # +2R wins each -- daily_loss_status only counts negative R
        _log_and_close(conn, f"W{i}.NS", outcome_price=110.0)
    assert _risk_gate_block_reason(conn) is None


# --- open exposure limit ------------------------------------------------------------


def test_max_open_trades_blocks_new_signals(conn):
    set_settings(conn, {"max_open_trades": 2})
    _log_open(conn, "O1.NS")
    _log_open(conn, "O2.NS")
    reason = _risk_gate_block_reason(conn)
    assert reason is not None
    assert "open trades" in reason.lower()


def test_open_trades_below_limit_does_not_block(conn):
    set_settings(conn, {"max_open_trades": 3})
    _log_open(conn, "O1.NS")
    assert _risk_gate_block_reason(conn) is None


def test_daily_loss_check_happens_before_open_exposure_check(conn):
    # Both limits breached at once -- daily loss is checked first (it's the
    # more severe "stop trading" signal) and should be the reported reason.
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01, "max_open_trades": 1})
    for i in range(3):
        _log_and_close(conn, f"L{i}.NS", outcome_price=95.0)
    _log_open(conn, "O1.NS")
    reason = _risk_gate_block_reason(conn)
    assert "daily loss" in reason.lower()


# --- regression guard: verify no signals row is fabricated by these tests ----------


def test_gate_check_itself_never_writes_a_signal(conn):
    set_settings(conn, {"max_daily_loss_pct": 0.03, "risk_pct_per_trade": 0.01})
    for i in range(3):
        _log_and_close(conn, f"L{i}.NS", outcome_price=95.0)
    before = len(get_all_trades(conn))
    _risk_gate_block_reason(conn)
    _risk_gate_block_reason(conn)
    after = len(get_all_trades(conn))
    assert before == after  # a pure read -- calling it repeatedly writes nothing
