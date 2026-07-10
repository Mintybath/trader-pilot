"""
tests/test_symbols_api.py

/api/v1/symbols and /api/v1/watchlists route tests, no network. Symbol
search's actual result content is network-dependent (yfinance's Search
endpoint) and was verified live during implementation, consistent with
this project's no-mocked-data testing philosophy (see tests/test_fetch.py) --
what's covered here is everything that fails BEFORE any network call
(schema validation) plus the fully local, DB-backed multi-watchlist surface.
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


# --- symbol search validation (pre-network) -----------------------------------


def test_search_rejects_empty_query(client):
    response = client.get("/api/v1/symbols/search?q=")
    assert response.status_code == 422


def test_search_rejects_query_over_max_length(client):
    response = client.get(f"/api/v1/symbols/search?q={'a' * 81}")
    assert response.status_code == 422


def test_search_rejects_out_of_range_limit(client):
    assert client.get("/api/v1/symbols/search?q=tcs&limit=0").status_code == 422
    assert client.get("/api/v1/symbols/search?q=tcs&limit=26").status_code == 422


# --- multi-watchlist CRUD ------------------------------------------------------


def test_default_and_favorites_seeded_via_api(client):
    lists = client.get("/api/v1/watchlists").json()
    assert {w["name"] for w in lists} == {"Default", "Favorites"}


def test_create_list_add_item_reorder_pin_flow(client):
    created = client.post("/api/v1/watchlists", json={"name": "Swing Trades"})
    assert created.status_code == 201
    list_id = created.json()["id"]

    for ticker in ("sbin.ns", "wipro.ns"):
        added = client.post(f"/api/v1/watchlists/{list_id}/items", json={"ticker": ticker})
        assert added.status_code == 201

    pinned = client.patch(f"/api/v1/watchlists/{list_id}/items/WIPRO.NS/pin", json={"pinned": True})
    assert pinned.status_code == 200
    assert pinned.json()["pinned"] == 1

    items = client.get(f"/api/v1/watchlists/{list_id}/items").json()
    assert [i["ticker"] for i in items] == ["WIPRO.NS", "SBIN.NS"]  # pinned first

    # unpin before testing reorder in isolation -- a pinned item always
    # sorts first regardless of sort_order, so reorder alone can't be
    # observed while something stays pinned.
    client.patch(f"/api/v1/watchlists/{list_id}/items/WIPRO.NS/pin", json={"pinned": False})
    reordered = client.patch(f"/api/v1/watchlists/{list_id}/order", json={"tickers": ["SBIN.NS", "WIPRO.NS"]})
    assert [i["ticker"] for i in reordered.json()] == ["SBIN.NS", "WIPRO.NS"]

    removed = client.delete(f"/api/v1/watchlists/{list_id}/items/SBIN.NS")
    assert removed.status_code == 200


def test_rename_and_delete_custom_list(client):
    created = client.post("/api/v1/watchlists", json={"name": "Temp"}).json()
    renamed = client.patch(f"/api/v1/watchlists/{created['id']}", json={"name": "Renamed"})
    assert renamed.json()["name"] == "Renamed"

    deleted = client.delete(f"/api/v1/watchlists/{created['id']}")
    assert deleted.status_code == 204

    names = {w["name"] for w in client.get("/api/v1/watchlists").json()}
    assert "Renamed" not in names


def test_default_list_cannot_be_deleted_via_api(client):
    default_id = next(w["id"] for w in client.get("/api/v1/watchlists").json() if w["name"] == "Default")
    response = client.delete(f"/api/v1/watchlists/{default_id}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION"


def test_duplicate_watchlist_name_rejected_via_api(client):
    client.post("/api/v1/watchlists", json={"name": "Dup"})
    response = client.post("/api/v1/watchlists", json={"name": "Dup"})
    assert response.status_code == 422


def test_add_item_to_missing_list_404_shape_is_validation_error(client):
    response = client.post("/api/v1/watchlists/99999/items", json={"ticker": "TCS.NS"})
    assert response.status_code == 422  # store raises ValueError -> VALIDATION envelope
    assert response.json()["error"]["code"] == "VALIDATION"


def test_legacy_flat_watchlist_api_still_works(client):
    # The original /api/v1/watchlist (singular) surface, now backed by the
    # Default list -- must keep working byte-for-byte for the existing
    # frontend, unaware anything changed underneath it.
    body = client.get("/api/v1/watchlist").json()
    assert "index" in body and "tickers" in body

    created = client.post("/api/v1/watchlist", json={"ticker": "sbin.ns"})
    assert created.status_code == 201
    assert created.json()["ticker"] == "SBIN.NS"


# --- recently viewed ------------------------------------------------------------


def test_recently_viewed_round_trip_via_api(client):
    assert client.post("/api/v1/watchlist/recent/tcs.ns").status_code == 204
    assert client.post("/api/v1/watchlist/recent/reliance.ns").status_code == 204

    recent = client.get("/api/v1/watchlist/recent").json()
    assert [r["ticker"] for r in recent] == ["RELIANCE.NS", "TCS.NS"]
