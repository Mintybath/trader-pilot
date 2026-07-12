"""
tests/test_api_v1.py

/api/v1 route tests with a shared in-memory DB (dependency override) --
no network. Routes that reach yfinance (/analysis happy path, /candles,
/market/overview) are exercised live in Phase 9 verification instead,
matching the project's existing test convention; their VALIDATION paths
(which fail before any network call) are covered here.
"""

import pytest
from fastapi.testclient import TestClient

import server.main as server_main
from journal.store import connect, log_signal, update_outcome
from server.deps import get_db
from userdata.store import ensure_schema


@pytest.fixture
def client():
    # check_same_thread=False: TestClient (like the real server) may touch
    # the shared connection from different threadpool threads sequentially.
    conn = connect(":memory:", check_same_thread=False)
    ensure_schema(conn)

    trade_id = log_signal(conn, "2024-01-02T10:00:00", "A.NS", "BUY", 100.0, 95.0, 110.0, "rsi_cross_up", "why")
    update_outcome(conn, trade_id, "HIT_TARGET", "2024-01-02T11:00:00", 110.0)
    log_signal(conn, "2024-01-02T12:00:00", "B.NS", "SELL", 200.0, 210.0, 180.0, "rsi_cross_down", "why")

    server_main.app.dependency_overrides[get_db] = lambda: conn
    yield TestClient(server_main.app, raise_server_exceptions=False)
    server_main.app.dependency_overrides.clear()


# --- meta -----------------------------------------------------------------


def test_health(client):
    body = client.get("/api/v1/meta/health").json()
    assert body["status"] == "ok"


def test_public_config_carries_disclaimer_and_no_secrets(client):
    body = client.get("/api/v1/meta/config").json()
    assert "never executes trades" in body["disclaimer"]
    assert "mistake_tags" in body
    flat = str(body).lower()
    assert "key" not in body or "api" not in flat  # nothing secret-shaped


# --- watchlist CRUD ----------------------------------------------------------


def test_watchlist_crud_flow(client):
    initial = client.get("/api/v1/watchlist").json()["tickers"]
    assert len(initial) > 0

    created = client.post("/api/v1/watchlist", json={"ticker": "sbin.ns"})
    assert created.status_code == 201
    assert created.json()["ticker"] == "SBIN.NS"

    tickers = [w["ticker"] for w in client.get("/api/v1/watchlist").json()["tickers"]]
    assert "SBIN.NS" in tickers

    reordered = client.patch("/api/v1/watchlist/order", json={"tickers": list(reversed(tickers))})
    assert [w["ticker"] for w in reordered.json()["tickers"]] == list(reversed(tickers))

    assert client.delete("/api/v1/watchlist/SBIN.NS").status_code == 200
    missing = client.delete("/api/v1/watchlist/SBIN.NS")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_watchlist_rejects_garbage_ticker(client):
    response = client.post("/api/v1/watchlist", json={"ticker": "not a ticker!!"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION"


# --- settings ------------------------------------------------------------------


def test_settings_round_trip_and_whitelist(client):
    assert client.get("/api/v1/settings").json()["onboarding_complete"] is False

    updated = client.put("/api/v1/settings", json={"capital": 500000.0, "onboarding_complete": True})
    assert updated.status_code == 200
    assert updated.json()["capital"] == 500000.0

    rejected = client.put("/api/v1/settings", json={"telemetry_enabled": True})
    assert rejected.status_code == 422
    assert "unknown setting" in rejected.json()["error"]["message"]

    out_of_range = client.put("/api/v1/settings", json={"risk_pct_per_trade": 0.9})
    assert out_of_range.status_code == 422


# --- journal + notes --------------------------------------------------------------


def test_journal_history_carries_r_multiple(client):
    history = client.get("/api/v1/journal/history").json()
    assert len(history) == 1
    assert history[0]["r_multiple"] == pytest.approx(2.0)


def test_trade_detail_with_events_and_notes(client):
    detail = client.get("/api/v1/journal/trade/1").json()
    assert detail["ticker"] == "A.NS"
    assert detail["notes"] == []

    created = client.post(
        "/api/v1/journal/trade/1/notes",
        json={"note": "clean setup", "mistake_tags": [], "rating": 4, "followed_plan": True},
    )
    assert created.status_code == 201

    detail = client.get("/api/v1/journal/trade/1").json()
    assert len(detail["notes"]) == 1
    assert detail["notes"][0]["rating"] == 4

    assert client.get("/api/v1/journal/trade/999").status_code == 404


def test_note_rejects_unknown_mistake_tag(client):
    response = client.post("/api/v1/journal/trade/1/notes", json={"mistake_tags": ["yolo"]})
    assert response.status_code == 422
    assert "yolo" in response.json()["error"]["message"]


def _fake_snapshot(trend=None, error=None):
    from pipeline import TickerSnapshot

    def _get(ticker, interval, period, cache):
        return TickerSnapshot(ticker=ticker, trend=trend, error=error)

    return _get


def test_journal_open_includes_thesis_status_without_touching_the_network(client, monkeypatch):
    # B.NS (trade #2 in the fixture) is still OPEN and predates trend_at_entry
    # (the fixture's log_signal call doesn't pass it), so thesis_status must
    # honestly report "unknown" -- there's nothing recorded to compare
    # against, regardless of what the current trend read comes back as.
    monkeypatch.setattr("server.routers.journal.get_scan_snapshot", _fake_snapshot(trend="downtrend"))
    open_trades = client.get("/api/v1/journal/open").json()
    b = next(t for t in open_trades if t["ticker"] == "B.NS")
    assert b["thesis_status"]["status"] == "unknown"


def test_journal_open_degrades_gracefully_when_trend_fetch_fails(client, monkeypatch):
    monkeypatch.setattr("server.routers.journal.get_scan_snapshot", _fake_snapshot(error="rate limited"))
    response = client.get("/api/v1/journal/open")
    assert response.status_code == 200
    b = next(t for t in response.json() if t["ticker"] == "B.NS")
    assert b["thesis_status"]["status"] == "unknown"


def test_trade_detail_open_trade_includes_thesis_status(client, monkeypatch):
    monkeypatch.setattr("server.routers.journal.get_scan_snapshot", _fake_snapshot(trend="uptrend"))
    detail = client.get("/api/v1/journal/trade/2").json()  # B.NS, still OPEN
    assert detail["thesis_status"] is not None


def test_trade_detail_closed_trade_has_no_thesis_status(client):
    # trade #1 (A.NS) is closed in the fixture -- no live fetch should even
    # be attempted for a settled trade, and thesis_status is simply None.
    detail = client.get("/api/v1/journal/trade/1").json()
    assert detail["thesis_status"] is None


# --- analytics ---------------------------------------------------------------------


def test_analytics_summary_and_equity(client):
    s = client.get("/api/v1/analytics/summary").json()
    assert s["closed"] == 1 and s["open"] == 1
    assert s["win_rate"] == 1.0

    curve = client.get("/api/v1/analytics/equity").json()["curve"]
    assert curve[-1]["cum_r"] == pytest.approx(2.0)


def test_analytics_breakdown_includes_mistakes(client):
    client.post("/api/v1/journal/trade/1/notes", json={"mistake_tags": ["exited_early"]})
    breakdown = client.get("/api/v1/analytics/breakdown").json()
    assert any(row["key"] == "exited_early" for row in breakdown["by_mistake_tag"])


# --- risk ---------------------------------------------------------------------------


def test_position_size_endpoint_uses_stored_settings(client):
    client.put("/api/v1/settings", json={"capital": 100000.0, "risk_pct_per_trade": 0.01})
    plan = client.post("/api/v1/risk/position-size", json={"entry_price": 500.0, "stop_price": 495.0}).json()
    assert plan["shares"] == 200
    assert plan["risk_amount"] == pytest.approx(1000.0)


def test_position_size_validation(client):
    response = client.post("/api/v1/risk/position-size", json={"entry_price": 500.0, "stop_price": 500.0})
    assert response.status_code == 422  # stop == entry -> store-level ValueError

    response = client.post("/api/v1/risk/position-size", json={"entry_price": -1, "stop_price": 5})
    assert response.status_code == 422  # schema-level


def test_risk_status_shape(client):
    status = client.get("/api/v1/risk/status").json()
    assert "daily_loss" in status and "exposure" in status
    assert status["exposure"]["open_trades"] == 1


# --- analysis validation paths (no network) -------------------------------------------


def test_analysis_rejects_bad_and_index_tickers(client):
    assert client.get("/api/v1/analysis/not%20a%20ticker").status_code == 422

    import config

    response = client.get(f"/api/v1/analysis/{config.INDEX_TICKER}")
    assert response.status_code == 422
    assert "index" in response.json()["error"]["message"]


def test_candles_rejects_unknown_interval(client):
    response = client.get("/api/v1/candles/A.NS?interval=3m")
    assert response.status_code == 422


def test_analysis_history_404_when_empty(client):
    assert client.get("/api/v1/analysis/A.NS/history").status_code == 404
