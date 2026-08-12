"""
userdata/store.py

User-owned data: watchlists, settings, trade notes, the analysis audit
trail, and recently-viewed tickers. Backed by Supabase Postgres via the
`supabase` REST client (PostgREST) -- see supabase/migrations/0001_init.sql
for the schema, which must be run once in the Supabase SQL Editor before
this module can do anything. All writes validated here (whitelisted setting
keys with type/range checks, ticker format checks) so no route ever writes
raw client input to the database unchecked.
"""

import json
import re
from datetime import datetime, timezone

from supabase import Client

import config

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


def ensure_schema(conn: Client) -> None:
    """Seed the Default/Favorites watchlists and Default's tickers from
    config.WATCHLIST the first time this runs against an empty database.
    Table creation itself lives in supabase/migrations/0001_init.sql (run
    once, manually, in the Supabase SQL Editor) -- PostgREST has no DDL
    access, so this function's job is now just seed data, not schema."""
    if conn.table("watchlists").select("id").limit(1).execute().data:
        return

    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    get_or_create_watchlist_id(conn, FAVORITES_LIST_NAME)
    for i, ticker in enumerate(config.WATCHLIST):
        conn.table("watchlist_items").upsert(
            {"watchlist_id": default_id, "ticker": ticker, "added_at": _now(), "sort_order": i},
            on_conflict="watchlist_id,ticker",
            ignore_duplicates=True,
        ).execute()


def get_or_create_watchlist_id(conn: Client, name: str) -> int:
    rows = conn.table("watchlists").select("id").eq("name", name).limit(1).execute().data
    if rows:
        return rows[0]["id"]
    max_rows = conn.table("watchlists").select("sort_order").order("sort_order", desc=True).limit(1).execute().data
    max_order = max_rows[0]["sort_order"] if max_rows else -1
    result = (
        conn.table("watchlists")
        .insert({"name": name, "created_at": _now(), "sort_order": max_order + 1})
        .execute()
    )
    return result.data[0]["id"]


def watchlist_id_by_name(conn: Client, name: str) -> int | None:
    """None if no watchlist with this name exists yet -- used by
    scanner/universe.py to check "has Scanner Universe been seeded?"
    without creating it as a side effect."""
    rows = conn.table("watchlists").select("id").eq("name", name).limit(1).execute().data
    return rows[0]["id"] if rows else None


# --- watchlist (Default-list wrappers, kept for backward compatibility) ----


def valid_ticker(ticker: str) -> bool:
    return bool(_TICKER_RE.match(ticker))


def get_watchlist(conn: Client) -> list[dict]:
    """The Default list's tickers, in order. Kept as the original flat API
    for backward compatibility -- for multi-list management use
    list_watchlists()/get_watchlist_items() below."""
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    return get_watchlist_items(conn, default_id)


def add_ticker(conn: Client, ticker: str, note: str | None = None) -> dict:
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    return add_watchlist_item(conn, default_id, ticker, note=note)


def remove_ticker(conn: Client, ticker: str) -> bool:
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    return remove_watchlist_item(conn, default_id, ticker.strip().upper())


def reorder_watchlist(conn: Client, tickers: list[str]) -> None:
    default_id = get_or_create_watchlist_id(conn, DEFAULT_LIST_NAME)
    reorder_watchlist_items(conn, default_id, tickers)


# --- multi-watchlist management -----------------------------------------


def list_watchlists(conn: Client) -> list[dict]:
    return conn.table("watchlists").select("*").order("sort_order").order("id").execute().data


def create_watchlist(conn: Client, name: str) -> dict:
    name = name.strip()
    if not name:
        raise ValueError("watchlist name cannot be empty")
    if len(name) > 60:
        raise ValueError("watchlist name must be 60 characters or fewer")
    if conn.table("watchlists").select("id").eq("name", name).limit(1).execute().data:
        raise ValueError(f"a watchlist named {name!r} already exists")
    watchlist_id = get_or_create_watchlist_id(conn, name)
    return conn.table("watchlists").select("*").eq("id", watchlist_id).limit(1).execute().data[0]


def rename_watchlist(conn: Client, watchlist_id: int, new_name: str) -> dict:
    new_name = new_name.strip()
    if not new_name:
        raise ValueError("watchlist name cannot be empty")
    rows = conn.table("watchlists").select("*").eq("id", watchlist_id).limit(1).execute().data
    if not rows:
        raise ValueError(f"no watchlist with id {watchlist_id}")
    if rows[0]["name"] in PROTECTED_LIST_NAMES:
        raise ValueError(f"the {rows[0]['name']!r} list cannot be renamed")
    clash = (
        conn.table("watchlists")
        .select("id")
        .eq("name", new_name)
        .neq("id", watchlist_id)
        .limit(1)
        .execute()
        .data
    )
    if clash:
        raise ValueError(f"a watchlist named {new_name!r} already exists")
    conn.table("watchlists").update({"name": new_name}).eq("id", watchlist_id).execute()
    return conn.table("watchlists").select("*").eq("id", watchlist_id).limit(1).execute().data[0]


def delete_watchlist(conn: Client, watchlist_id: int) -> None:
    rows = conn.table("watchlists").select("*").eq("id", watchlist_id).limit(1).execute().data
    if not rows:
        raise ValueError(f"no watchlist with id {watchlist_id}")
    if rows[0]["name"] in PROTECTED_LIST_NAMES:
        raise ValueError(f"the {rows[0]['name']!r} list cannot be deleted")
    conn.table("watchlist_items").delete().eq("watchlist_id", watchlist_id).execute()
    conn.table("watchlists").delete().eq("id", watchlist_id).execute()


def get_watchlist_items(conn: Client, watchlist_id: int) -> list[dict]:
    """Items on one list, pinned first, then by sort order -- dragging to
    reorder only ever needs to reorder within these two tiers."""
    return (
        conn.table("watchlist_items")
        .select("*")
        .eq("watchlist_id", watchlist_id)
        .order("pinned", desc=True)
        .order("sort_order")
        .order("id")
        .execute()
        .data
    )


def add_watchlist_item(conn: Client, watchlist_id: int, ticker: str, note: str | None = None) -> dict:
    ticker = ticker.strip().upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    if not conn.table("watchlists").select("id").eq("id", watchlist_id).limit(1).execute().data:
        raise ValueError(f"no watchlist with id {watchlist_id}")

    max_rows = (
        conn.table("watchlist_items")
        .select("sort_order")
        .eq("watchlist_id", watchlist_id)
        .order("sort_order", desc=True)
        .limit(1)
        .execute()
        .data
    )
    max_order = max_rows[0]["sort_order"] if max_rows else -1
    conn.table("watchlist_items").upsert(
        {"watchlist_id": watchlist_id, "ticker": ticker, "added_at": _now(), "sort_order": max_order + 1, "note": note},
        on_conflict="watchlist_id,ticker",
        ignore_duplicates=True,
    ).execute()
    return (
        conn.table("watchlist_items")
        .select("*")
        .eq("watchlist_id", watchlist_id)
        .eq("ticker", ticker)
        .limit(1)
        .execute()
        .data[0]
    )


def remove_watchlist_item(conn: Client, watchlist_id: int, ticker: str) -> bool:
    result = (
        conn.table("watchlist_items")
        .delete()
        .eq("watchlist_id", watchlist_id)
        .eq("ticker", ticker.upper())
        .execute()
    )
    return len(result.data) > 0


def reorder_watchlist_items(conn: Client, watchlist_id: int, tickers: list[str]) -> None:
    for i, ticker in enumerate(tickers):
        conn.table("watchlist_items").update({"sort_order": i}).eq("watchlist_id", watchlist_id).eq(
            "ticker", ticker.upper()
        ).execute()


def set_item_pinned(conn: Client, watchlist_id: int, ticker: str, pinned: bool) -> dict:
    ticker = ticker.upper()
    result = (
        conn.table("watchlist_items")
        .update({"pinned": pinned})
        .eq("watchlist_id", watchlist_id)
        .eq("ticker", ticker)
        .execute()
    )
    if not result.data:
        raise ValueError(f"{ticker} is not on watchlist {watchlist_id}")
    return result.data[0]


# --- recently viewed -------------------------------------------------------


def record_recently_viewed(conn: Client, ticker: str, limit: int = RECENTLY_VIEWED_LIMIT) -> None:
    """Upsert `ticker` as just-viewed, then trim the table down to the
    `limit` most recent tickers -- a rolling recency list, not a growing log."""
    ticker = ticker.strip().upper()
    if not valid_ticker(ticker):
        raise ValueError(f"invalid ticker format: {ticker!r}")
    conn.table("recently_viewed").upsert(
        {"ticker": ticker, "last_viewed_at": _now()}, on_conflict="ticker"
    ).execute()

    # Everything past the top `limit` most-recently-viewed rows gets dropped.
    stale = (
        conn.table("recently_viewed")
        .select("ticker")
        .order("last_viewed_at", desc=True)
        .range(limit, limit + 10_000)
        .execute()
        .data
    )
    if stale:
        conn.table("recently_viewed").delete().in_("ticker", [r["ticker"] for r in stale]).execute()


def get_recently_viewed(conn: Client, limit: int = RECENTLY_VIEWED_LIMIT) -> list[dict]:
    return (
        conn.table("recently_viewed")
        .select("ticker, last_viewed_at")
        .order("last_viewed_at", desc=True)
        .limit(limit)
        .execute()
        .data
    )


def get_last_analyzed(conn: Client) -> dict[str, str]:
    """ticker -> most recent candle timestamp it was analyzed on, read from
    last_analyzed_view (supabase/migrations/0001_init.sql), a thin
    MAX(candle_ts)-per-ticker view over analysis_snapshots -- PostgREST
    can't express that GROUP BY directly, so the aggregate lives in the
    view instead of a Python-side one."""
    rows = conn.table("last_analyzed_view").select("ticker, last_ts").execute().data
    return {r["ticker"]: r["last_ts"] for r in rows}


# --- settings ---------------------------------------------------------------


def get_settings(conn: Client) -> dict:
    """All settings, defaults filled in for anything unset."""
    stored = {row["key"]: row["value"] for row in conn.table("settings").select("key, value").execute().data}
    out = {}
    for key, (type_, _lo, _hi, default) in SETTING_SPECS.items():
        if key in stored:
            raw = json.loads(stored[key])
            out[key] = type_(raw) if type_ is not bool else bool(raw)
        else:
            out[key] = default
    return out


def set_settings(conn: Client, updates: dict) -> dict:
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
        conn.table("settings").upsert(
            {"key": key, "value": json.dumps(value), "updated_at": _now()}, on_conflict="key"
        ).execute()
    return get_settings(conn)


# --- trade notes --------------------------------------------------------------


def add_trade_note(
    conn: Client,
    trade_id: int,
    note: str = "",
    mistake_tags: list[str] | None = None,
    emotion: str | None = None,
    followed_plan: bool | None = None,
    rating: int | None = None,
) -> dict:
    if not conn.table("signals").select("id").eq("id", trade_id).limit(1).execute().data:
        raise ValueError(f"no trade with id {trade_id}")
    tags = mistake_tags or []
    invalid = [t for t in tags if t not in MISTAKE_TAGS]
    if invalid:
        raise ValueError(f"unknown mistake tag(s): {invalid} -- allowed: {list(MISTAKE_TAGS)}")
    if emotion is not None and emotion not in EMOTIONS:
        raise ValueError(f"unknown emotion: {emotion!r} -- allowed: {list(EMOTIONS)}")
    if rating is not None and not (1 <= rating <= 5):
        raise ValueError("rating must be 1-5")

    row = {
        "trade_id": trade_id,
        "created_at": _now(),
        "note": note,
        "mistake_tags": ",".join(tags),
        "emotion": emotion,
        "followed_plan": followed_plan,
        "rating": rating,
    }
    result = conn.table("trade_notes").insert(row).execute()
    return get_trade_note(conn, result.data[0]["id"])


def get_trade_note(conn: Client, note_id: int) -> dict:
    row = conn.table("trade_notes").select("*").eq("id", note_id).limit(1).execute().data[0]
    row["mistake_tags"] = [t for t in row["mistake_tags"].split(",") if t]
    return row


def get_trade_notes(conn: Client, trade_id: int | None = None) -> list[dict]:
    query = conn.table("trade_notes").select("*")
    if trade_id is not None:
        query = query.eq("trade_id", trade_id)
    rows = query.order("created_at").execute().data
    out = []
    for d in rows:
        d["mistake_tags"] = [t for t in d["mistake_tags"].split(",") if t]
        out.append(d)
    return out


# --- analysis audit trail --------------------------------------------------------


def record_analysis(
    conn: Client,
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
    row = {
        "ticker": ticker,
        "interval": interval,
        "candle_ts": candle_ts,
        "created_at": _now(),
        "verdict": verdict,
        "confidence": confidence,
        "payload": json.dumps(payload),
    }
    result = conn.table("analysis_snapshots").upsert(
        row, on_conflict="ticker,interval,candle_ts", ignore_duplicates=True
    ).execute()
    return len(result.data) > 0


def get_analysis_history(conn: Client, ticker: str | None = None, limit: int = 200) -> list[dict]:
    query = conn.table("analysis_snapshots").select("id, ticker, interval, candle_ts, created_at, verdict, confidence")
    if ticker is not None:
        query = query.eq("ticker", ticker)
    return query.order("candle_ts", desc=True).limit(limit).execute().data
