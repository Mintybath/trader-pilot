"""server/routers/journal.py -- read the paper-trade journal; write ONLY
user notes. Signal rows stay machine-written (pipeline.py), full stop."""

import sqlite3

from fastapi import APIRouter, Depends

from journal.store import get_all_trades, get_open_trades, get_trade_events
from pipeline import compute_r_multiple
from server.deps import get_db
from server.errors import NotFoundError
from server.schemas import TradeNoteCreate
from userdata.store import add_trade_note, get_trade_notes

router = APIRouter(prefix="/api/v1/journal", tags=["journal"])


@router.get("/open")
def open_trades(conn: sqlite3.Connection = Depends(get_db)):
    trades = get_open_trades(conn)
    return [{**t, "events": get_trade_events(conn, t["id"])} for t in trades]


@router.get("/history")
def history(conn: sqlite3.Connection = Depends(get_db)):
    closed = [t for t in get_all_trades(conn) if t["status"] != "OPEN"]
    return [{**t, "r_multiple": compute_r_multiple(t)} for t in closed]


@router.get("/trade/{trade_id}")
def trade_detail(trade_id: int, conn: sqlite3.Connection = Depends(get_db)):
    row = conn.execute("SELECT * FROM signals WHERE id = ?", (trade_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"no trade with id {trade_id}")
    trade = dict(row)
    return {
        **trade,
        "r_multiple": compute_r_multiple(trade),
        "events": get_trade_events(conn, trade_id),
        "notes": get_trade_notes(conn, trade_id),
    }


@router.get("/trade/{trade_id}/notes")
def notes(trade_id: int, conn: sqlite3.Connection = Depends(get_db)):
    return get_trade_notes(conn, trade_id)


@router.post("/trade/{trade_id}/notes", status_code=201)
def create_note(trade_id: int, body: TradeNoteCreate, conn: sqlite3.Connection = Depends(get_db)):
    return add_trade_note(
        conn,
        trade_id,
        note=body.note,
        mistake_tags=body.mistake_tags,
        emotion=body.emotion,
        followed_plan=body.followed_plan,
        rating=body.rating,
    )
