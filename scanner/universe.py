"""
scanner/universe.py

The scan universe IS a watchlist -- "Scanner Universe", protected like
Default/Favorites (userdata.store.PROTECTED_LIST_NAMES) because
get_scan_universe() below always looks it up by that fixed name. Seeded
once from the curated static list in universe_seed.py; from then on it's
fully user-editable through the exact same add_watchlist_item/
remove_watchlist_item functions every other watchlist uses -- "configurable
and user-extensible without changing code," reusing CRUD that already
exists rather than building a parallel mechanism.
"""

import sqlite3

from scanner.universe_seed import DEFAULT_SCAN_UNIVERSE
from userdata.store import (
    SCANNER_UNIVERSE_LIST_NAME,
    add_watchlist_item,
    get_or_create_watchlist_id,
    get_watchlist_items,
    remove_watchlist_item,
)


def ensure_scanner_universe_seeded(conn: sqlite3.Connection) -> None:
    """Idempotent: seeds the curated default list into "Scanner Universe"
    only if that watchlist doesn't exist yet. Once created (even if the
    user has since removed every symbol from it), never reseeds -- an
    empty universe the user deliberately emptied stays empty, the same
    "the user's edits are the source of truth after first run" contract
    config.WATCHLIST's own one-time seeding already established."""
    existing = conn.execute(
        "SELECT id FROM watchlists WHERE name = ?", (SCANNER_UNIVERSE_LIST_NAME,)
    ).fetchone()
    if existing is not None:
        return

    universe_id = get_or_create_watchlist_id(conn, SCANNER_UNIVERSE_LIST_NAME)
    for ticker in DEFAULT_SCAN_UNIVERSE:
        add_watchlist_item(conn, universe_id, ticker)


def get_scan_universe(conn: sqlite3.Connection) -> list[str]:
    """The tickers the scanner currently evaluates, in list order."""
    ensure_scanner_universe_seeded(conn)
    universe_id = get_or_create_watchlist_id(conn, SCANNER_UNIVERSE_LIST_NAME)
    return [item["ticker"] for item in get_watchlist_items(conn, universe_id)]


def add_to_universe(conn: sqlite3.Connection, ticker: str) -> dict:
    ensure_scanner_universe_seeded(conn)
    universe_id = get_or_create_watchlist_id(conn, SCANNER_UNIVERSE_LIST_NAME)
    return add_watchlist_item(conn, universe_id, ticker)


def remove_from_universe(conn: sqlite3.Connection, ticker: str) -> bool:
    ensure_scanner_universe_seeded(conn)
    universe_id = get_or_create_watchlist_id(conn, SCANNER_UNIVERSE_LIST_NAME)
    return remove_watchlist_item(conn, universe_id, ticker)
