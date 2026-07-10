"""
server/routers/watchlist.py

Two surfaces:
  /api/v1/watchlist        -- the original flat CRUD, unchanged, operating
                               on "the Default list" (see userdata/store.py)
  /api/v1/watchlists       -- multi-list management: create/rename/delete
                               lists, add/remove/pin/reorder items within
                               one, plus recently-viewed
"""

import sqlite3

from fastapi import APIRouter, Depends

import config
from server.deps import get_db
from server.errors import NotFoundError
from server.schemas import (
    PinUpdate,
    WatchlistAdd,
    WatchlistCreate,
    WatchlistItemAdd,
    WatchlistItemOrder,
    WatchlistOrder,
    WatchlistRename,
)
from userdata.store import (
    add_ticker,
    add_watchlist_item,
    create_watchlist,
    delete_watchlist,
    get_recently_viewed,
    get_watchlist,
    get_watchlist_items,
    list_watchlists,
    record_recently_viewed,
    remove_ticker,
    remove_watchlist_item,
    rename_watchlist,
    reorder_watchlist,
    reorder_watchlist_items,
    set_item_pinned,
)

router = APIRouter(tags=["watchlist"])


# --- legacy flat API (operates on the Default list) -------------------------


@router.get("/api/v1/watchlist")
def list_watchlist(conn: sqlite3.Connection = Depends(get_db)):
    return {"index": config.INDEX_TICKER, "tickers": get_watchlist(conn)}


@router.post("/api/v1/watchlist", status_code=201)
def create(body: WatchlistAdd, conn: sqlite3.Connection = Depends(get_db)):
    return add_ticker(conn, body.ticker, body.note)


@router.delete("/api/v1/watchlist/{ticker}")
def delete(ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    if not remove_ticker(conn, ticker.upper()):
        raise NotFoundError(f"{ticker} is not on the watchlist")
    return {"removed": ticker.upper()}


@router.patch("/api/v1/watchlist/order")
def reorder(body: WatchlistOrder, conn: sqlite3.Connection = Depends(get_db)):
    reorder_watchlist(conn, [t.upper() for t in body.tickers])
    return {"tickers": get_watchlist(conn)}


@router.get("/api/v1/watchlist/recent")
def recent(limit: int = 20, conn: sqlite3.Connection = Depends(get_db)):
    return get_recently_viewed(conn, limit=min(limit, 50))


@router.post("/api/v1/watchlist/recent/{ticker}", status_code=204)
def mark_recently_viewed(ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    record_recently_viewed(conn, ticker)


# --- multi-list management ---------------------------------------------------


@router.get("/api/v1/watchlists")
def list_all(conn: sqlite3.Connection = Depends(get_db)):
    return list_watchlists(conn)


@router.post("/api/v1/watchlists", status_code=201)
def create_list(body: WatchlistCreate, conn: sqlite3.Connection = Depends(get_db)):
    return create_watchlist(conn, body.name)


@router.patch("/api/v1/watchlists/{watchlist_id}")
def rename_list(watchlist_id: int, body: WatchlistRename, conn: sqlite3.Connection = Depends(get_db)):
    return rename_watchlist(conn, watchlist_id, body.name)


@router.delete("/api/v1/watchlists/{watchlist_id}", status_code=204)
def delete_list(watchlist_id: int, conn: sqlite3.Connection = Depends(get_db)):
    delete_watchlist(conn, watchlist_id)


@router.get("/api/v1/watchlists/{watchlist_id}/items")
def list_items(watchlist_id: int, conn: sqlite3.Connection = Depends(get_db)):
    return get_watchlist_items(conn, watchlist_id)


@router.post("/api/v1/watchlists/{watchlist_id}/items", status_code=201)
def add_item(watchlist_id: int, body: WatchlistItemAdd, conn: sqlite3.Connection = Depends(get_db)):
    return add_watchlist_item(conn, watchlist_id, body.ticker, note=body.note)


@router.delete("/api/v1/watchlists/{watchlist_id}/items/{ticker}")
def remove_item(watchlist_id: int, ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    if not remove_watchlist_item(conn, watchlist_id, ticker):
        raise NotFoundError(f"{ticker} is not on watchlist {watchlist_id}")
    return {"removed": ticker.upper()}


@router.patch("/api/v1/watchlists/{watchlist_id}/order")
def reorder_items(watchlist_id: int, body: WatchlistItemOrder, conn: sqlite3.Connection = Depends(get_db)):
    reorder_watchlist_items(conn, watchlist_id, body.tickers)
    return get_watchlist_items(conn, watchlist_id)


@router.patch("/api/v1/watchlists/{watchlist_id}/items/{ticker}/pin")
def pin_item(watchlist_id: int, ticker: str, body: PinUpdate, conn: sqlite3.Connection = Depends(get_db)):
    return set_item_pinned(conn, watchlist_id, ticker, body.pinned)
