"""server/routers/watchlist.py -- user-managed watchlist CRUD."""

import sqlite3

from fastapi import APIRouter, Depends

import config
from server.deps import get_db
from server.errors import NotFoundError
from server.schemas import WatchlistAdd, WatchlistOrder
from userdata.store import add_ticker, get_watchlist, remove_ticker, reorder_watchlist

router = APIRouter(prefix="/api/v1/watchlist", tags=["watchlist"])


@router.get("")
def list_watchlist(conn: sqlite3.Connection = Depends(get_db)):
    return {"index": config.INDEX_TICKER, "tickers": get_watchlist(conn)}


@router.post("", status_code=201)
def create(body: WatchlistAdd, conn: sqlite3.Connection = Depends(get_db)):
    return add_ticker(conn, body.ticker, body.note)


@router.delete("/{ticker}")
def delete(ticker: str, conn: sqlite3.Connection = Depends(get_db)):
    if not remove_ticker(conn, ticker.upper()):
        raise NotFoundError(f"{ticker} is not on the watchlist")
    return {"removed": ticker.upper()}


@router.patch("/order")
def reorder(body: WatchlistOrder, conn: sqlite3.Connection = Depends(get_db)):
    reorder_watchlist(conn, [t.upper() for t in body.tickers])
    return {"tickers": get_watchlist(conn)}
