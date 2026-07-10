"""
tests/test_scanner_api.py

/api/v1/scanner route tests, no network -- validation paths and universe
CRUD only (the actual scan/intraday/swing/long-term/{ticker} endpoints all
touch yfinance and were verified live during implementation, matching this
project's established convention for network-touching routes; see
tests/test_api_v1.py's docstring for the same split on /analysis).
"""

import pytest
from fastapi.testclient import TestClient

import server.main as server_main
from journal.store import connect
from server.deps import get_db
from userdata.store import ensure_schema


@pytest.fixture
def client():
    conn = connect(":memory:", check_same_thread=False)
    ensure_schema(conn)
    server_main.app.dependency_overrides[get_db] = lambda: conn
    yield TestClient(server_main.app, raise_server_exceptions=False)
    server_main.app.dependency_overrides.clear()


def test_filters_endpoint_lists_all_strategy_filters(client):
    response = client.get("/api/v1/scanner/filters")
    assert response.status_code == 200
    filters = response.json()["filters"]
    assert "Breakout" in filters and "Low Risk" in filters and "ETF" in filters


def test_universe_endpoint_returns_seeded_default(client):
    response = client.get("/api/v1/scanner/universe")
    assert response.status_code == 200
    tickers = response.json()["tickers"]
    assert len(tickers) >= 150
    assert "RELIANCE.NS" in tickers


def test_universe_add_and_remove_round_trip(client):
    added = client.post("/api/v1/scanner/universe/zomato.ns")
    assert added.status_code == 201

    tickers = client.get("/api/v1/scanner/universe").json()["tickers"]
    assert "ZOMATO.NS" in tickers

    removed = client.delete("/api/v1/scanner/universe/ZOMATO.NS")
    assert removed.status_code == 200

    missing = client.delete("/api/v1/scanner/universe/ZOMATO.NS")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_ticker_detail_rejects_invalid_ticker_format(client):
    response = client.get("/api/v1/scanner/not%20a%20ticker")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION"


def test_ticker_detail_rejects_unknown_mode(client):
    response = client.get("/api/v1/scanner/TCS.NS?mode=nonsense")
    assert response.status_code == 422
