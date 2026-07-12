"""
journal/store.py

Local, file-based paper-trading log -- every time the rule engine fires a
BUY or SELL, the entry price, stop, target, and full explanation are
written here so past signals can be reviewed later and checked against
what actually happened. Built on Python's built-in `sqlite3` module (no
extra dependency): one `signals` table that gets a new row on each fired
signal, later updated in place once journal/evaluator.py determines an
outcome.

No real trades, no broker connection -- this file only ever reads/writes a
local .db file. It never sends an order anywhere.
"""

import sqlite3
from pathlib import Path

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,           -- candle timestamp the signal fired on (ISO 8601)
    ticker TEXT NOT NULL,
    signal_type TEXT NOT NULL,         -- 'BUY' or 'SELL'
    entry_price REAL NOT NULL,
    stop_price REAL NOT NULL,          -- LIVE stop -- journal/trade_manager.py may move
                                        -- this to breakeven as the trade progresses
    original_stop_price REAL NOT NULL, -- the stop as first computed at entry, never
                                        -- changes -- used to compute R (initial risk)
    target_price REAL NOT NULL,        -- never changes (no target trailing in this tool)
    rule_fired TEXT NOT NULL,          -- comma-separated condition names that fired
    explanation TEXT NOT NULL,         -- full plain-English explanation, saved verbatim
    status TEXT NOT NULL DEFAULT 'OPEN',  -- 'OPEN', 'HIT_TARGET', or 'HIT_STOP'
    outcome_timestamp TEXT,            -- candle timestamp the outcome was determined on
    outcome_price REAL                 -- stop_price or target_price, whichever was hit
);
"""

TRADE_EVENTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS trade_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id INTEGER NOT NULL REFERENCES signals(id),
    event_type TEXT NOT NULL,          -- 'MOVE_STOP_TO_BREAKEVEN' or 'SCALE_OUT'
    timestamp TEXT NOT NULL,           -- candle timestamp the event fired on
    price REAL NOT NULL,               -- price associated with the event
    position_pct REAL,                 -- SCALE_OUT: % of position closed; NULL otherwise
    explanation TEXT NOT NULL
);
"""


def connect(db_path: str = DB_PATH, check_same_thread: bool = True) -> sqlite3.Connection:
    """
    Open (creating if needed) the journal database and ensure its schema
    exists. `db_path=":memory:"` gives an in-memory database, useful for
    tests that shouldn't touch disk.

    `check_same_thread=False` is for the FastAPI server only, whose
    threadpool may open a connection on one thread and use it on another
    within the same request -- each connection is still used strictly
    sequentially. The CLI keeps the safe default.

    Returns a connection with row_factory set to sqlite3.Row, so query
    results can be turned into plain dicts with dict(row).
    """
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    conn.execute(TRADE_EVENTS_SCHEMA)
    _migrate_add_original_stop_price(conn)
    _migrate_add_trend_at_entry(conn)
    conn.commit()
    return conn


def _migrate_add_original_stop_price(conn: sqlite3.Connection) -> None:
    """
    Databases created before the trade manager existed won't have
    `original_stop_price`. Add it if missing, backfilled from the existing
    `stop_price` -- a safe assumption for pre-trade-manager rows, since
    their stop could never have moved (that feature didn't exist yet).
    """
    columns = [row[1] for row in conn.execute("PRAGMA table_info(signals)")]
    if "original_stop_price" not in columns:
        conn.execute("ALTER TABLE signals ADD COLUMN original_stop_price REAL")
        conn.execute("UPDATE signals SET original_stop_price = stop_price WHERE original_stop_price IS NULL")


def _migrate_add_trend_at_entry(conn: sqlite3.Connection) -> None:
    """
    The one deliberate, minimal touch to this previously-untouched table
    for the Live Trade Assistant (journal/trade_manager.py's
    thesis_status()): a single nullable column recording the trend
    classification (structure.swings.classify_trend) that was true at the
    moment a signal was logged, so it can later be compared against the
    ticker's CURRENT trend to notice a flip. No backfill -- rows logged
    before this feature shipped honestly have NULL here (unknown context),
    never a guessed value.
    """
    columns = [row[1] for row in conn.execute("PRAGMA table_info(signals)")]
    if "trend_at_entry" not in columns:
        conn.execute("ALTER TABLE signals ADD COLUMN trend_at_entry TEXT")


def log_signal(
    conn: sqlite3.Connection,
    timestamp: str,
    ticker: str,
    signal_type: str,
    entry_price: float,
    stop_price: float,
    target_price: float,
    rule_fired: str,
    explanation: str,
    trend_at_entry: str | None = None,
) -> int:
    """Insert a new OPEN paper trade. Returns its row id.

    original_stop_price is set equal to stop_price at insert time -- the
    live stop hasn't moved yet, so they start out identical. original_stop_price
    stays fixed from here on even if journal/trade_manager.py later moves
    stop_price to breakeven, since it's what R (initial risk) is measured
    against.

    trend_at_entry (optional, appended last) records the trend
    classification true at the moment of logging, read later by
    journal/trade_manager.py's thesis_status() to notice if it has since
    flipped against the position.
    """
    cursor = conn.execute(
        """
        INSERT INTO signals
            (timestamp, ticker, signal_type, entry_price, stop_price,
             original_stop_price, target_price, rule_fired, explanation, status,
             trend_at_entry)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
        """,
        (
            timestamp,
            ticker,
            signal_type,
            entry_price,
            stop_price,
            stop_price,
            target_price,
            rule_fired,
            explanation,
            trend_at_entry,
        ),
    )
    conn.commit()
    return cursor.lastrowid


def get_open_trades(conn: sqlite3.Connection, ticker: str | None = None) -> list[dict]:
    """All trades still awaiting a stop/target outcome, optionally filtered
    to one ticker."""
    if ticker is not None:
        rows = conn.execute(
            "SELECT * FROM signals WHERE status = 'OPEN' AND ticker = ? ORDER BY timestamp",
            (ticker,),
        )
    else:
        rows = conn.execute("SELECT * FROM signals WHERE status = 'OPEN' ORDER BY timestamp")
    return [dict(row) for row in rows]


def get_all_trades(conn: sqlite3.Connection, ticker: str | None = None) -> list[dict]:
    """Every trade ever logged (any status), newest first -- used for the
    performance summary report."""
    if ticker is not None:
        rows = conn.execute(
            "SELECT * FROM signals WHERE ticker = ? ORDER BY timestamp DESC", (ticker,)
        )
    else:
        rows = conn.execute("SELECT * FROM signals ORDER BY timestamp DESC")
    return [dict(row) for row in rows]


def signal_already_logged(conn: sqlite3.Connection, ticker: str, timestamp: str) -> bool:
    """
    True if a signal has already been logged for this exact ticker and
    candle timestamp. Guards against duplicate rows if the CLI is re-run
    more than once against the same still-forming candle (yfinance keeps
    updating the most recent candle's OHLC in real time until it closes).
    """
    row = conn.execute(
        "SELECT 1 FROM signals WHERE ticker = ? AND timestamp = ? LIMIT 1", (ticker, timestamp)
    ).fetchone()
    return row is not None


def update_outcome(
    conn: sqlite3.Connection,
    trade_id: int,
    status: str,
    outcome_timestamp: str,
    outcome_price: float,
) -> None:
    """Mark a trade closed with its outcome ('HIT_TARGET' or 'HIT_STOP')."""
    conn.execute(
        "UPDATE signals SET status = ?, outcome_timestamp = ?, outcome_price = ? WHERE id = ?",
        (status, outcome_timestamp, outcome_price, trade_id),
    )
    conn.commit()


def update_stop_price(conn: sqlite3.Connection, trade_id: int, new_stop_price: float) -> None:
    """Move a trade's LIVE stop (e.g. to breakeven). original_stop_price is
    untouched, so R (initial risk) can still be computed correctly later."""
    conn.execute("UPDATE signals SET stop_price = ? WHERE id = ?", (new_stop_price, trade_id))
    conn.commit()


def log_trade_event(
    conn: sqlite3.Connection,
    trade_id: int,
    event_type: str,
    timestamp: str,
    price: float,
    position_pct: float | None,
    explanation: str,
) -> int:
    """Record an in-trade management action ('MOVE_STOP_TO_BREAKEVEN' or
    'SCALE_OUT') against an open trade. Returns the new event's row id."""
    cursor = conn.execute(
        """
        INSERT INTO trade_events (trade_id, event_type, timestamp, price, position_pct, explanation)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (trade_id, event_type, timestamp, price, position_pct, explanation),
    )
    conn.commit()
    return cursor.lastrowid


def get_trade_events(conn: sqlite3.Connection, trade_id: int) -> list[dict]:
    """All trade-management events logged for one trade, oldest first."""
    rows = conn.execute(
        "SELECT * FROM trade_events WHERE trade_id = ? ORDER BY timestamp", (trade_id,)
    )
    return [dict(row) for row in rows]


def trade_event_exists(conn: sqlite3.Connection, trade_id: int, event_type: str) -> bool:
    """
    True if `event_type` has already been logged for this trade, ever.
    Each event type is a one-time state transition (a trade's stop moves to
    breakeven once, scales out once) -- this is the idempotency guard that
    stops journal/trade_manager.py from re-triggering the same action on a
    later candle, or on a repeat CLI run over the same data.
    """
    row = conn.execute(
        "SELECT 1 FROM trade_events WHERE trade_id = ? AND event_type = ? LIMIT 1",
        (trade_id, event_type),
    ).fetchone()
    return row is not None
