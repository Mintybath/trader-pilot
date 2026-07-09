"""
tests/test_server_app.py

Route-level smoke tests for the FastAPI server using TestClient (no real
server, no network) -- the direct port of the retired Flask
test_dashboard_app.py. Routes that call pipeline.py's snapshot functions
(/api/snapshot, /api/candles) ultimately hit the network and are verified
live instead (same pattern as tests/test_fetch.py, tests/test_pipeline.py).
What IS covered: routes that only touch config or the local DB, using an
in-memory database via a get_db dependency override (isolating tests from
the real storage/journal.db, the same way tests/test_journal.py always uses
connect(":memory:")).
"""

from fastapi.testclient import TestClient

import server.main as server_main
from journal.store import connect as real_connect
from journal.store import log_signal, log_trade_event, update_outcome
from server.deps import get_db


def _seeded_memory_db():
    conn = real_connect(":memory:")
    open_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rules", "explanation")
    log_trade_event(conn, open_id, "MOVE_STOP_TO_BREAKEVEN", "2024-01-02T10:15:00", 100.0, None, "moved to breakeven")

    closed_id = log_signal(conn, "2024-01-02T09:00:00", "B.NS", "SELL", 200.0, 210.0, 180.0, "rules", "explanation")
    update_outcome(conn, closed_id, "HIT_TARGET", "2024-01-02T09:30:00", 180.0)

    return conn


def _client_with_memory_db() -> TestClient:
    server_main.app.dependency_overrides[get_db] = lambda: _seeded_memory_db()
    return TestClient(server_main.app)


def teardown_function():
    server_main.app.dependency_overrides.clear()


def test_watchlist_route_returns_config_values():
    client = TestClient(server_main.app)

    response = client.get("/api/watchlist")

    assert response.status_code == 200
    body = response.json()
    assert "index" in body and "tickers" in body
    assert isinstance(body["tickers"], list)


def test_journal_open_returns_only_open_trades_with_events():
    client = _client_with_memory_db()

    response = client.get("/api/journal/open")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["ticker"] == "A.NS"
    assert body[0]["status"] == "OPEN"
    assert len(body[0]["events"]) == 1
    assert body[0]["events"][0]["event_type"] == "MOVE_STOP_TO_BREAKEVEN"


def test_journal_history_returns_only_closed_trades_with_r_multiple():
    client = _client_with_memory_db()

    response = client.get("/api/journal/history")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["ticker"] == "B.NS"
    assert body[0]["status"] == "HIT_TARGET"
    # SELL entry=200, original_stop=210 (R=10), outcome=180 -> gain=20 -> 2.0R
    assert body[0]["r_multiple"] == 2.0


def test_root_route_returns_501_when_frontend_not_built(monkeypatch, tmp_path):
    # Isolated from the real dist via a monkeypatched path pointing at an
    # empty temp dir -- locks in graceful (not crashing) behavior for a
    # fresh clone before its first `npm run build`.
    monkeypatch.setattr(server_main, "FRONTEND_DIST", tmp_path)
    client = TestClient(server_main.app)

    response = client.get("/")

    assert response.status_code == 501
    assert "not built" in response.json()["error"]


def test_root_route_serves_built_index_when_present(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<html>built dashboard</html>")
    monkeypatch.setattr(server_main, "FRONTEND_DIST", tmp_path)
    client = TestClient(server_main.app)

    response = client.get("/")

    assert response.status_code == 200
    assert b"built dashboard" in response.content


def test_unknown_static_asset_returns_404_json(tmp_path, monkeypatch):
    monkeypatch.setattr(server_main, "FRONTEND_DIST", tmp_path)
    client = TestClient(server_main.app)

    response = client.get("/does-not-exist.js")

    assert response.status_code == 404


def test_path_traversal_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(server_main, "FRONTEND_DIST", tmp_path)
    client = TestClient(server_main.app)

    response = client.get("/..%2F..%2Fconfig.py")

    assert response.status_code == 404


def test_security_headers_present_on_every_response():
    client = TestClient(server_main.app)

    response = client.get("/api/watchlist")

    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
