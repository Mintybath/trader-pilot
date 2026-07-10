"""
tests/test_userdata_watchlists.py

Multi-watchlist management: create/rename/delete lists, item add/remove/
pin/reorder, undeletable Default/Favorites, recently-viewed capping, and
last-analyzed (reused from analysis_snapshots, not new storage).

tests/test_userdata.py already covers the legacy flat watchlist API
(get_watchlist/add_ticker/remove_ticker/reorder_watchlist) and the
Default-list migration -- this file covers everything added on top.
"""

import pytest

from journal.store import connect
from userdata.store import (
    DEFAULT_LIST_NAME,
    FAVORITES_LIST_NAME,
    add_watchlist_item,
    create_watchlist,
    delete_watchlist,
    ensure_schema,
    get_last_analyzed,
    get_recently_viewed,
    get_watchlist_items,
    list_watchlists,
    record_analysis,
    record_recently_viewed,
    remove_watchlist_item,
    rename_watchlist,
    reorder_watchlist_items,
    set_item_pinned,
)


@pytest.fixture
def conn():
    c = connect(":memory:")
    ensure_schema(c)
    return c


# --- list lifecycle -----------------------------------------------------------


def test_default_and_favorites_are_seeded(conn):
    names = {w["name"] for w in list_watchlists(conn)}
    assert names == {DEFAULT_LIST_NAME, FAVORITES_LIST_NAME}


def test_create_rename_delete_custom_list(conn):
    created = create_watchlist(conn, "Swing Trades")
    assert created["name"] == "Swing Trades"

    renamed = rename_watchlist(conn, created["id"], "Swing Setups")
    assert renamed["name"] == "Swing Setups"

    delete_watchlist(conn, created["id"])
    assert "Swing Setups" not in {w["name"] for w in list_watchlists(conn)}


def test_duplicate_list_name_rejected(conn):
    create_watchlist(conn, "Momentum")
    with pytest.raises(ValueError, match="already exists"):
        create_watchlist(conn, "Momentum")


def test_empty_list_name_rejected(conn):
    with pytest.raises(ValueError):
        create_watchlist(conn, "   ")


def test_default_and_favorites_cannot_be_renamed_or_deleted(conn):
    default_id = next(w["id"] for w in list_watchlists(conn) if w["name"] == DEFAULT_LIST_NAME)
    favorites_id = next(w["id"] for w in list_watchlists(conn) if w["name"] == FAVORITES_LIST_NAME)

    with pytest.raises(ValueError, match="cannot be renamed"):
        rename_watchlist(conn, default_id, "New Name")
    with pytest.raises(ValueError, match="cannot be deleted"):
        delete_watchlist(conn, favorites_id)


def test_operations_on_missing_list_raise(conn):
    with pytest.raises(ValueError, match="no watchlist"):
        rename_watchlist(conn, 99999, "X")
    with pytest.raises(ValueError, match="no watchlist"):
        delete_watchlist(conn, 99999)
    with pytest.raises(ValueError, match="no watchlist"):
        add_watchlist_item(conn, 99999, "TCS.NS")


# --- items: add/remove/reorder/pin --------------------------------------------


def test_add_item_rejects_invalid_ticker(conn):
    custom = create_watchlist(conn, "Custom")
    with pytest.raises(ValueError, match="invalid ticker"):
        add_watchlist_item(conn, custom["id"], "not a ticker")


def test_pin_sorts_item_first_regardless_of_add_order(conn):
    custom = create_watchlist(conn, "Custom")
    add_watchlist_item(conn, custom["id"], "sbin.ns")
    add_watchlist_item(conn, custom["id"], "wipro.ns")

    set_item_pinned(conn, custom["id"], "WIPRO.NS", True)
    items = get_watchlist_items(conn, custom["id"])

    assert [i["ticker"] for i in items] == ["WIPRO.NS", "SBIN.NS"]
    assert items[0]["pinned"] == 1

    # unpin restores plain sort-order precedence
    set_item_pinned(conn, custom["id"], "WIPRO.NS", False)
    items = get_watchlist_items(conn, custom["id"])
    assert [i["ticker"] for i in items] == ["SBIN.NS", "WIPRO.NS"]


def test_pin_unknown_item_raises(conn):
    custom = create_watchlist(conn, "Custom")
    with pytest.raises(ValueError, match="not on watchlist"):
        set_item_pinned(conn, custom["id"], "TCS.NS", True)


def test_reorder_items_drag_to_reorder(conn):
    custom = create_watchlist(conn, "Custom")
    for t in ("A.NS", "B.NS", "C.NS"):
        add_watchlist_item(conn, custom["id"], t)

    reorder_watchlist_items(conn, custom["id"], ["C.NS", "A.NS", "B.NS"])
    assert [i["ticker"] for i in get_watchlist_items(conn, custom["id"])] == ["C.NS", "A.NS", "B.NS"]


def test_remove_item_returns_false_when_absent(conn):
    custom = create_watchlist(conn, "Custom")
    assert remove_watchlist_item(conn, custom["id"], "GHOST.NS") is False


def test_same_ticker_can_live_on_multiple_lists_independently(conn):
    favorites_id = next(w["id"] for w in list_watchlists(conn) if w["name"] == FAVORITES_LIST_NAME)
    custom = create_watchlist(conn, "Custom")

    add_watchlist_item(conn, favorites_id, "TCS.NS")
    add_watchlist_item(conn, custom["id"], "TCS.NS")
    remove_watchlist_item(conn, custom["id"], "TCS.NS")

    assert "TCS.NS" in [i["ticker"] for i in get_watchlist_items(conn, favorites_id)]
    assert "TCS.NS" not in [i["ticker"] for i in get_watchlist_items(conn, custom["id"])]


# --- recently viewed -----------------------------------------------------------


def test_recently_viewed_orders_most_recent_first(conn):
    record_recently_viewed(conn, "a.ns")
    record_recently_viewed(conn, "b.ns")
    record_recently_viewed(conn, "a.ns")  # re-viewing bumps it back to the top

    tickers = [r["ticker"] for r in get_recently_viewed(conn)]
    assert tickers == ["A.NS", "B.NS"]


def test_recently_viewed_is_capped(conn):
    for i in range(5):
        record_recently_viewed(conn, f"T{i}.NS", limit=3)

    tickers = [r["ticker"] for r in get_recently_viewed(conn, limit=10)]
    assert len(tickers) == 3
    assert tickers == ["T4.NS", "T3.NS", "T2.NS"]  # only the 3 most recent survive


def test_recently_viewed_rejects_invalid_ticker(conn):
    with pytest.raises(ValueError):
        record_recently_viewed(conn, "nonsense ticker!!")


# --- last analyzed (reused from analysis_snapshots) ---------------------------


def test_last_analyzed_reads_from_analysis_snapshots(conn):
    assert get_last_analyzed(conn) == {}

    record_analysis(conn, "A.NS", "15m", "2024-01-02T10:00:00", "WAIT", 55, {})
    record_analysis(conn, "A.NS", "15m", "2024-01-02T10:15:00", "BUY", 80, {})
    record_analysis(conn, "B.NS", "15m", "2024-01-02T09:00:00", "WAIT", 40, {})

    result = get_last_analyzed(conn)
    assert result == {"A.NS": "2024-01-02T10:15:00", "B.NS": "2024-01-02T09:00:00"}
