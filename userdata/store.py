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

-- Multi-watchlist system. The original flat `watchlist` table above is
-- kept (untouched schema, still seeded from config.WATCHLIST) and
-- one-time migrated into a "Default" entry here -- see
-- _migrate_watchlist_to_multi_list(). get_watchlist/add_ticker/
-- remove_ticker/reorder_watchlist all become thin wrappers over the
-- Default list so existing callers (tests, the original frontend) keep
-- working unmodified, while multi-list management uses the functions
-- below directly.
CREATE TABLE IF NOT EXISTS watchlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS watchlist_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    watchlist_id INTEGER NOT NULL REFERENCES watchlists(id),
    ticker TEXT NOT NULL,
    added_at TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    pinned INTEGER NOT NULL DEFAULT 0,
    note TEXT,
    UNIQUE (watchlist_id, ticker)
);

-- One row per ticker a user has actually looked at in the UI (distinct
-- from analysis_snapshots, which records when the ENGINE last ran on a
-- ticker, not when a human viewed it). Capped to the most recent N by
-- record_recently_viewed -- a rolling recency list, not a permanent log.
CREATE TABLE IF NOT EXISTS recently_viewed (
    ticker TEXT PRIMARY KEY,
    last_viewed_at TEXT NOT NULL
);
"""

DEFAULT_LIST_NAME = "Default"
FAVORITES_LIST_NAME = "Favorites"
SCANNER_UNIVERSE_LIST_NAME = "Scanner Universe"
PROTECTED_LIST_NAMES = (DEFAULT_LIST_NAME, FAVORITES_LIST_NAME, SCANNER_UNIVERSE_LIST_NAME)
RECENTLY_VIEWED_LIMIT = 20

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
    _migrate_watchlist_to_multi_list(conn)


def get_or_create_watchlist_id(conn: sqlite3.Connection, name: str) -> int:
    row = conn.execute("SELECT id FROM watchlists WHERE name = ?", (name,)).fetchone()
    if row is not None:
        return row["id"]
    max_order = conn.execute("SELECT COALESCE(MAX(sort_order), -1) FROM watchlists").fetchone()[0]
    cursor = conn.execute(
        "INSERT INTO watchlists (name, created_at, sort_order) VALUES (?, ?, ?)",
        (name, _now(), max_order + 1),
    )
    return cursor.lastrowid


def _migrate_watchlist_to_multi_list(conn: sqlite3.Connection) -> None:
    """
    One-time migration: copy the original flat `watchlist` table's rows
    into a "Default" entry in the new watchlists/watchlist_items tables,
    and seed an undeletable "Favorites" list alongside it. Guarded by
    `watchlists` being empty, so it runs exactly once per database -- the
    same idempotent-migration pattern journal/store.py's
    _migrate_add_original_stop_price already uses. A database that already
    has a populated flat `watchlist` table (an existing user's tickers)
    migrates those tickers, not config.WATCHLIST's defaults -- no data
    loss on upgrade.
    """
    if conn.execute("SELECT COUNT(*) FROM watchlists").fetchone()[0] > 0:
        return

    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    get_or_create_watchlist_id(conn, FAVORITES_LIST_NAME)

    old_rows = conn.execute("SELECT ticker, added_at, sort_order, note FROM watchlist ORDER BY sort_order, id")
    for row in old_rows:
        conn.execute(
            "INSERT OR IGNORE INTO watchlist_items (watchlist_id, ticker, added_at, sort_order, note) "
            "VALUES (?, ?, ?, ?, ?)",
            (default_id, row["ticker"], row["added_at"], row["sort_order"], row["note"]),
        )
    conn.commit()


# --- watchlist ---------------------------------------------------------------


def valid_ticker(ticker: str) -> bool:
    return bool(_TICKER_RE.match(ticker))


def get_watchlist(conn: sqlite3.Connection) -> list[dict]:
    """The Default list's tickers, in order. Kept as the original flat API
    for backward compatibility -- for multi-list management use
    list_watchlists()/get_watchlist_items() below."""
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    return get_watchlist_items(conn, default_id)


def add_ticker(conn: sqlite3.Connection, ticker: str, note: str | None = None) -> dict:
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    return add_watchlist_item(conn, default_id, ticker, note=note)


def remove_ticker(conn: sqlite3.Connection, ticker: str) -> bool:
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    return remove_watchlist_item(conn, default_id, ticker.strip().upper())


def reorder_watchlist(conn: sqlite3.Connection, tickers: list[str]) -> None:
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    reorder_watchlist_items(conn, default_id, tickers)


# --- multi-watchlist management -----------------------------------------


def list_watchlists(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute("SELECT * FROM watchlists ORDER BY sort_order, id")
    return [dict(r) for r in rows]


def create_watchlist(conn: sqlite3.Connection, name: str) -> dict:
    name = name.strip()
    if not name:
        raise ValueError("watchlist name cannot be empty")
    if len(name) > 60:
        raise ValueError("watchlist name must be 60 characters or fewer")
    if conn.execute("SELECT 1 FROM watchlists WHERE name = ?", (name,)).fetchone():
        raise ValueError(f"a watchlist named {name!r} already exists")
    watchlist_id = get_or_create_watchlist_id(conn, name)
    conn.commit()
    return dict(conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone())


def rename_watchlist(conn: sqlite3.Connection, watchlist_id: int, new_name: str) -> dict:
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("watchlist name cannot be empty")
    row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone()
    if row is None:
        raise ValueError(f"no watchlist with id {watchlist_id}")
    if row["name"] in PROTECTED_LIST_NAMES:
        raise ValueError(f"the {row['name']!r} list cannot be renamed")
    if conn.execute("SELECT 1 FROM watchlists WHERE name = ? AND id != ?", (new_name, watchlist_id)).fetchone():
        raise ValueError(f"a watchlist named {new_name!r} already exists")
    conn.execute("UPDATE watchlists SET name = ? WHERE id = ?", (new_name, watchlist_id))
    conn.commit()
    return dict(conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone())


def delete_watchlist(conn: sqlite3.Connection, watchlist_id: int) -> None:
    row = conn.execute("SELECT * FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone()
    if row is None:
        raise ValueError(f"no watchlist with id {watchlist_id}")
    if row["name"] in PROTECTED_LIST_NAMES:
        raise ValueError(f"the {row['name']!r} list cannot be deleted")
    conn.execute("DELETE FROM watchlist_items WHERE watchlist_id = ?", (watchlist_id,))
    conn.execute("DELETE FROM watchlists WHERE id = ?", (watchlist_id,))
    conn.commit()


def get_watchlist_items(conn: sqlite3.Connection, watchlist_id: int) -> list[dict]:
    """Items on one list, pinned first, then by sort order -- dragging to
    reorder only ever needs to reorder within these two tiers."""
    rows = conn.execute(
        "SELECT * FROM watchlist_items WHERE watchlist_id = ? ORDER BY pinned DESC, sort_order, id",
        (watchlist_id,),
    )
    return [dict(r) for r in rows]


def add_watchlist_item(conn: sqlite3.Connection, watchlist_id: int, ticker: str, note: str | None = None) -> dict:
    ticker = ticker.strip().upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    if not conn.execute("SELECT 1 FROM watchlists WHERE id = ?", (watchlist_id,)).fetchone():
        raise ValueError(f"no watchlist with id {watchlist_id}")

    max_order = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) FROM watchlist_items WHERE watchlist_id = ?", (watchlist_id,)
    ).fetchone()[0]
    conn.execute(
        "INSERT OR IGNORE INTO watchlist_items (watchlist_id, ticker, added_at, sort_order, note) "
        "VALUES (?, ?, ?, ?, ?)",
        (watchlist_id, ticker, _now(), max_order + 1, note),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM watchlist_items WHERE watchlist_id = ? AND ticker = ?", (watchlist_id, ticker)
        ).fetchone()
    )


def remove_watchlist_item(conn: sqlite3.Connection, watchlist_id: int, ticker: str) -> bool:
    cur = conn.execute(
        "DELETE FROM watchlist_items WHERE watchlist_id = ? AND ticker = ?", (watchlist_id, ticker.upper())
    )
    conn.commit()
    return cur.rowcount > 0


def reorder_watchlist_items(conn: sqlite3.Connection, watchlist_id: int, tickers: list[str]) -> None:
    for i, ticker in enumerate(tickers):
        conn.execute(
            "UPDATE watchlist_items SET sort_order = ? WHERE watchlist_id = ? AND ticker = ?",
            (i, watchlist_id, ticker.upper()),
        )
    conn.commit()


def set_item_pinned(conn: sqlite3.Connection, watchlist_id: int, ticker: str, pinned: bool) -> dict:
    ticker = ticker.upper()
    cur = conn.execute(
        "UPDATE watchlist_items SET pinned = ? WHERE watchlist_id = ? AND ticker = ?",
        (int(pinned), watchlist_id, ticker),
    )
    if cur.rowcount == 0:
        raise ValueError(f"{ticker} is not on watchlist {watchlist_id}")
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM watchlist_items WHERE watchlist_id = ? AND ticker = ?", (watchlist_id, ticker)
        ).fetchone()
    )


# --- recently viewed -------------------------------------------------------


def record_recently_viewed(conn: sqlite3.Connection, ticker: str, limit: int = RECENTLY_VIEWED_LIMIT) -> None:
    """Upsert `ticker` as just-viewed, then trim the table down to the
    `limit` most recent tickers -- a rolling recency list, not a growing log."""
    ticker = ticker.strip().upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    conn.execute(
        "INSERT INTO recently_viewed (ticker, last_viewed_at) VALUES (?, ?) "
        "ON CONFLICT(ticker) DO UPDATE SET last_viewed_at = excluded.last_viewed_at",
        (ticker, _now()),
    )
    conn.execute(
        "DELETE FROM recently_viewed WHERE ticker NOT IN "
        "(SELECT ticker FROM recently_viewed ORDER BY last_viewed_at DESC LIMIT ?)",
        (limit,),
    )
    conn.commit()


def get_recently_viewed(conn: sqlite3.Connection, limit: int = RECENTLY_VIEWED_LIMIT) -> list[dict]:
    rows = conn.execute(
        "SELECT ticker, last_viewed_at FROM recently_viewed ORDER BY last_viewed_at DESC LIMIT ?", (limit,)
    )
    return [dict(r) for r in rows]


def get_last_analyzed(conn: sqlite3.Connection) -> dict[str, str]:
    """ticker -> most recent candle timestamp it was analyzed on, read
    straight from the existing analysis_snapshots audit table -- "last
    analyzed" already IS that table's MAX(candle_ts) per ticker, so this
    reuses it rather than tracking a second, redundant timestamp."""
    rows = conn.execute("SELECT ticker, MAX(candle_ts) AS last_ts FROM analysis_snapshots GROUP BY ticker")
    return {r["ticker"]: r["last_ts"] for r in rows}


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
