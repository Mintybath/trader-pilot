"""
userdata/store.py

User-owned tables, same CREATE-IF-NOT-EXISTS style as journal/store.py.
All writes validated here (whitelisted setting keys with type/range checks,
ticker format checks) so no route ever writes raw client input to disk.
"""

import json
import re
import sqlite3
from datetime import datetime, timezone

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL UNIQUE,
    added_at TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    note TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trade_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id INTEGER NOT NULL REFERENCES signals(id),
    created_at TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    mistake_tags TEXT NOT NULL DEFAULT '',   -- comma-separated, from MISTAKE_TAGS
    emotion TEXT,
    followed_plan INTEGER,                    -- 1/0/NULL
    rating INTEGER                            -- 1-5 self review
);

CREATE TABLE IF NOT EXISTS analysis_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    interval TEXT NOT NULL,
    candle_ts TEXT NOT NULL,
    created_at TEXT NOT NULL,
    verdict TEXT NOT NULL,
    confidence REAL NOT NULL,
    payload TEXT NOT NULL,                    -- JSON: the full serialized analysis
    UNIQUE (ticker, interval, candle_ts)
);
"""

# The fixed mistake vocabulary -- fixed so analytics/breakdown.py can
# aggregate honestly instead of fuzzy-matching free text.
MISTAKE_TAGS = (
    "chased_entry",
    "ignored_stop",
    "moved_stop_wider",
    "oversized",
    "counter_trend",
    "no_plan",
    "exited_early",
    "revenge_trade",
    "boredom_trade",
    "ignored_no_trade",
)

EMOTIONS = ("calm", "confident", "anxious", "fomo", "frustrated", "bored")

_TICKER_RE = re.compile(r"^[A-Z0-9^][A-Z0-9.\-&^]{0,19}$")

# Whitelisted settings: key -> (type, min, max, default). Anything else is
# rejected at the store layer, not just the route layer.
SETTING_SPECS = {
    "capital": (float, 1_000.0, 1_000_000_000.0, config.DEFAULT_CAPITAL),
    "risk_pct_per_trade": (float, 0.001, 0.05, config.DEFAULT_RISK_PCT_PER_TRADE),
    "max_daily_loss_pct": (float, 0.005, 0.2, config.DEFAULT_MAX_DAILY_LOSS_PCT),
    "max_open_trades": (int, 1, 20, config.DEFAULT_MAX_OPEN_TRADES),
    "refresh_seconds": (int, 15, 3600, 30),
    "onboarding_complete": (bool, None, None, False),
    "reduced_motion": (bool, None, None, False),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the user-data tables and seed the watchlist from
    config.WATCHLIST the first time (config stays the CLI's source of
    truth; this table is the dashboard's)."""
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0] == 0:
        for i, ticker in enumerate(config.WATCHLIST):
            conn.execute(
                "INSERT OR IGNORE INTO watchlist (ticker, added_at, sort_order) VALUES (?, ?, ?)",
                (ticker, _now(), i),
            )
    conn.commit()


# --- watchlist ---------------------------------------------------------------


def valid_ticker(ticker: str) -> bool:
    return bool(_TICKER_RE.match(ticker))


def get_watchlist(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM watchlist ORDER BY sort_order, id")
    return [dict(r) for r in rows]


def add_ticker(conn: sqlite3.Connection, ticker: str, note: str | None = None) -> dict:
    ticker = ticker.strip().upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    max_order = conn.execute("SELECT COALESCE(MAX(sort_order), -1) FROM watchlist").fetchone()[0]
    conn.execute(
        "INSERT OR IGNORE INTO watchlist (ticker, added_at, sort_order, note) VALUES (?, ?, ?, ?)",
        (ticker, _now(), max_order + 1, note),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM watchlist WHERE ticker = ?", (ticker,)).fetchone())


def remove_ticker(conn: sqlite3.Connection, ticker: str) -> bool:
    cur = conn.execute("DELETE FROM watchlist WHERE ticker = ?", (ticker,))
    conn.commit()
    return cur.rowcount > 0


def reorder_watchlist(conn: sqlite3.Connection, tickers: list[str]) -> None:
    for i, ticker in enumerate(tickers):
        conn.execute("UPDATE watchlist SET sort_order = ? WHERE ticker = ?", (i, ticker))
    conn.commit()


# --- settings ---------------------------------------------------------------


def get_settings(conn: sqlite3.Connection) -> dict:
    """All settings, defaults filled in for anything unset."""
    stored = {row["key"]: row["value"] for row in conn.execute("SELECT key, value FROM settings")}
    out = {}
    for key, (type_, _lo, _hi, default) in SETTING_SPECS.items():
        if key in stored:
            raw = json.loads(stored[key])
            out[key] = type_(raw) if type_ is not bool else bool(raw)
        else:
            out[key] = default
    return out


def set_settings(conn: sqlite3.Connection, updates: dict) -> dict:
    """Validate against SETTING_SPECS (unknown key / bad type / out of
    range all raise ValueError) then persist. Returns the merged result."""
    for key, value in updates.items():
        if key not in SETTING_SPECS:
            raise ValueError(f"unknown setting: {key!r}")
        type_, lo, hi, _default = SETTING_SPECS[key]
        if type_ is bool:
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be a boolean")
        elif type_ is int:
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{key} must be an integer")
        else:
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"{key} must be a number")
        if lo is not None and not (lo <= value <= hi):
            raise ValueError(f"{key} must be between {lo} and {hi}")

    for key, value in updates.items():
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
            (key, json.dumps(value), _now()),
        )
    conn.commit()
    return get_settings(conn)


# --- trade notes --------------------------------------------------------------


def add_trade_note(
    conn: sqlite3.Connection,
    trade_id: int,
    note: str = "",
    mistake_tags: list[str] | None = None,
    emotion: str | None = None,
    followed_plan: bool | None = None,
    rating: int | None = None,
) -> dict:
    if not conn.execute("SELECT 1 FROM signals WHERE id = ?", (trade_id,)).fetchone():
        raise ValueError(f"no trade with id {trade_id}")
    tags = mistake_tags or []
    invalid = [t for t in tags if t not in MISTAKE_TAGS]
    if invalid:
        raise ValueError(f"unknown mistake tag(s): {invalid} -- allowed: {list(MISTAKE_TAGS)}")
    if emotion is not None and emotion not in EMOTIONS:
        raise ValueError(f"unknown emotion: {emotion!r} -- allowed: {list(EMOTIONS)}")
    if rating is not None and not (1 <= rating <= 5):
        raise ValueError("rating must be 1-5")

    cur = conn.execute(
        "INSERT INTO trade_notes (trade_id, created_at, note, mistake_tags, emotion, followed_plan, rating) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (trade_id, _now(), note, ",".join(tags), emotion,
         None if followed_plan is None else int(followed_plan), rating),
    )
    conn.commit()
    return get_trade_note(conn, cur.lastrowid)


def get_trade_note(conn: sqlite3.Connection, note_id: int) -> dict:
    row = dict(conn.execute("SELECT * FROM trade_notes WHERE id = ?", (note_id,)).fetchone())
    row["mistake_tags"] = [t for t in row["mistake_tags"].split(",") if t]
    return row


def get_trade_notes(conn: sqlite3.Connection, trade_id: int | None = None) -> list[dict]:
    if trade_id is not None:
        rows = conn.execute("SELECT * FROM trade_notes WHERE trade_id = ? ORDER BY created_at", (trade_id,))
    else:
        rows = conn.execute("SELECT * FROM trade_notes ORDER BY created_at")
    out = []
    for r in rows:
        d = dict(r)
        d["mistake_tags"] = [t for t in d["mistake_tags"].split(",") if t]
        out.append(d)
    return out


# --- analysis audit trail --------------------------------------------------------


def record_analysis(
    conn: sqlite3.Connection,
    ticker: str,
    interval: str,
    candle_ts: str,
    verdict: str,
    confidence: float,
    payload: dict,
) -> bool:
    """Insert one audit row per (ticker, interval, candle) -- re-analyses of
    the same candle are no-ops (same idempotency idea as
    journal.store.signal_already_logged). Returns True if inserted."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO analysis_snapshots "
        "(ticker, interval, candle_ts, created_at, verdict, confidence, payload) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ticker, interval, candle_ts, _now(), verdict, confidence, json.dumps(payload)),
    )
    conn.commit()
    return cur.rowcount > 0


def get_analysis_history(conn: sqlite3.Connection, ticker: str | None = None, limit: int = 200) -> list[dict]:
    if ticker is not None:
        rows = conn.execute(
            "SELECT id, ticker, interval, candle_ts, created_at, verdict, confidence "
            "FROM analysis_snapshots WHERE ticker = ? ORDER BY candle_ts DESC LIMIT ?",
            (ticker, limit),
        )
    else:
        rows = conn.execute(
            "SELECT id, ticker, interval, candle_ts, created_at, verdict, confidence "
            "FROM analysis_snapshots ORDER BY candle_ts DESC LIMIT ?",
            (limit,),
        )
    return [dict(r) for r in rows]
