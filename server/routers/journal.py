"""server/routers/journal.py -- read the paper-trade journal; write ONLY
user notes. Signal rows stay machine-written (pipeline.py), full stop."""

import sqlite3

from fastapi import APIRouter, Depends

import config
from journal.store import get_all_trades, get_open_trades, get_trade_events
from journal.trade_manager import thesis_status
from pipeline import compute_r_multiple
from scanner.snapshot import get_scan_snapshot
from server.deps import candle_cache, get_db
from server.errors import NotFoundError
from server.schemas import TradeNoteCreate
from userdata.store import add_trade_note, get_trade_notes

router = APIRouter(prefix="/api/v1/journal", tags=["journal"])


def _current_trend(ticker: str) -> str | None:
    """A cheap, read-only trend read for the Live Trade Assistant -- reuses
    scanner.snapshot.get_scan_snapshot() (no journal side effects, shares
    the same candle cache the chart's interval switcher already uses) so
    checking an open trade's thesis never risks writing a second signal
    for a ticker that already has one open."""
    snap = get_scan_snapshot(ticker, interval=config.INTERVAL, period=config.PERIOD, cache=candle_cache)
    return None if snap.error else snap.trend


@router.get("/open")
def open_trades(conn: sqlite3.Connection = Depends(get_db)):
    trades = get_open_trades(conn)
    return [
        {**t, "events": get_trade_events(conn, t["id"]), "thesis_status": thesis_status(t, _current_trend(t["ticker"]))}
        for t in trades
    ]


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
        # Only meaningful for a still-open trade -- a closed trade's thesis
        # question is already settled by its outcome.
        "thesis_status": thesis_status(trade, _current_trend(trade["ticker"])) if trade["status"] == "OPEN" else None,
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
