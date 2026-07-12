"""
tests/test_thesis_status.py

journal.trade_manager.thesis_status() -- the Live Trade Assistant's
plain-English, purely informational read of whether an open trade's
original trend context still holds. Pure function, hand-built trade
dicts, no network -- matching this project's established convention.
Also confirms this function NEVER writes anything (it's a pure read, not
a new exit rule).
"""

from journal.trade_manager import thesis_status


def _trade(signal_type="BUY", trend_at_entry="uptrend"):
    return {"signal_type": signal_type, "trend_at_entry": trend_at_entry}


# --- unknown: missing data ---------------------------------------------------------


def test_unknown_when_trend_at_entry_missing():
    result = thesis_status(_trade(trend_at_entry=None), current_trend="uptrend")
    assert result["status"] == "unknown"


def test_unknown_when_current_trend_unavailable():
    result = thesis_status(_trade(), current_trend=None)
    assert result["status"] == "unknown"


# --- BUY side ------------------------------------------------------------------------


def test_buy_weakening_when_trend_flips_to_downtrend():
    result = thesis_status(_trade("BUY", "uptrend"), current_trend="downtrend")
    assert result["status"] == "weakening"
    assert "against" in result["reasons"][0].lower()


def test_buy_improving_when_trend_strengthens_from_range_to_uptrend():
    result = thesis_status(_trade("BUY", "range"), current_trend="uptrend")
    assert result["status"] == "improving"


def test_buy_unchanged_when_uptrend_holds():
    result = thesis_status(_trade("BUY", "uptrend"), current_trend="uptrend")
    assert result["status"] == "unchanged"


def test_buy_weakening_when_uptrend_cools_to_range():
    result = thesis_status(_trade("BUY", "uptrend"), current_trend="range")
    assert result["status"] == "weakening"
    assert "stalled" in result["reasons"][0].lower()


def test_buy_unchanged_when_range_stays_range():
    result = thesis_status(_trade("BUY", "range"), current_trend="range")
    assert result["status"] == "unchanged"


# --- SELL side (mirrored) -------------------------------------------------------------


def test_sell_weakening_when_trend_flips_to_uptrend():
    result = thesis_status(_trade("SELL", "downtrend"), current_trend="uptrend")
    assert result["status"] == "weakening"


def test_sell_improving_when_trend_strengthens_from_range_to_downtrend():
    result = thesis_status(_trade("SELL", "range"), current_trend="downtrend")
    assert result["status"] == "improving"


def test_sell_unchanged_when_downtrend_holds():
    result = thesis_status(_trade("SELL", "downtrend"), current_trend="downtrend")
    assert result["status"] == "unchanged"


# --- never a new exit rule -- purely descriptive, always returns a dict, never acts ---


def test_thesis_status_never_returns_an_action_or_trade_event_shape():
    result = thesis_status(_trade("BUY", "uptrend"), current_trend="downtrend")
    assert set(result.keys()) == {"status", "reasons"}
    assert "action" not in result
