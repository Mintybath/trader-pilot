"""
tests/test_dashboard_app.py

Route-level smoke tests using Flask's test_client() (no real server, no
network). Routes that call pipeline.py's snapshot functions (/api/snapshot,
/api/candles) ultimately call fetch_ohlcv, which talks to the network --
consistent with this project's existing pattern (see tests/test_fetch.py,
tests/test_pipeline.py), those are verified live rather than here. What IS
covered: routes that only touch config or the local DB, using an in-memory
database via monkeypatching dashboard.app.connect (isolating tests from the
real storage/journal.db, the same way tests/test_journal.py always uses
connect(":memory:") directly).
"""

import dashboard.app as dashboard_app
from journal.store import connect as real_connect
from journal.store import log_signal, log_trade_event


def _seeded_memory_db():
    conn = real_connect(":memory:")
    open_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")
    log_trade_event(conn, open_id, "MOVE_STOP_TO_BREAKEVEN", "2024-01-02T10:15:00", 100.0, None, "moved to breakeven")

    closed_id = log_signal(conn, "2024-01-02T09:00:00", "B.NS", "SELL", 200.0, 210.0, 180.0, "rules", "explanation")
    from journal.store import update_outcome

    update_outcome(conn, closed_id, "HIT_TARGET", "2024-01-02T09:30:00", 180.0)

    return conn


def test_watchlist_route_returns_config_values():
    client = dashboard_app.app.test_client()

    response = client.get("/api/watchlist")

    assert response.status_code == 200
    body = response.get_json()
    assert "index" in body and "tickers" in body
    assert isinstance(body["tickers"], list)


def test_journal_open_returns_only_open_trades_with_events(monkeypatch):
    monkeypatch.setattr(dashboard_app, "connect", lambda: _seeded_memory_db())
    client = dashboard_app.app.test_client()

    response = client.get("/api/journal/open")

    assert response.status_code == 200
    body = response.get_json()
    assert len(body) == 1
    assert body[0]["ticker"] == "A.NS"
    assert body[0]["status"] == "OPEN"
    assert len(body[0]["events"]) == 1
    assert body[0]["events"][0]["event_type"] == "MOVE_STOP_TO_BREAKEVEN"


def test_journal_history_returns_only_closed_trades_with_r_multiple(monkeypatch):
    monkeypatch.setattr(dashboard_app, "connect", lambda: _seeded_memory_db())
    client = dashboard_app.app.test_client()

    response = client.get("/api/journal/history")

    assert response.status_code == 200
    body = response.get_json()
    assert len(body) == 1
    assert body[0]["ticker"] == "B.NS"
    assert body[0]["status"] == "HIT_TARGET"
    # SELL entry=200, original_stop=210 (R=10), outcome=180 -> gain=20 -> 2.0R
    assert body[0]["r_multiple"] == 2.0


def test_root_route_returns_501_when_frontend_not_built(monkeypatch, tmp_path):
    # Isolated from the real dashboard/frontend/dist (which normally exists
    # once built) via a monkeypatched path pointing at an empty temp dir --
    # this locks in graceful (not crashing) behavior for a fresh clone
    # before its first `npm run build`, regardless of this repo's own state.
    monkeypatch.setattr(dashboard_app, "FRONTEND_DIST", tmp_path)
    client = dashboard_app.app.test_client()

    response = client.get("/")

    assert response.status_code == 501
    assert "not built" in response.get_json()["error"]


def test_root_route_serves_built_index_when_present(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<html>built dashboard</html>")
    monkeypatch.setattr(dashboard_app, "FRONTEND_DIST", tmp_path)
    client = dashboard_app.app.test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"built dashboard" in response.data


def test_unknown_static_asset_returns_404_json():
    client = dashboard_app.app.test_client()

    response = client.get("/does-not-exist.js")

    assert response.status_code == 404
