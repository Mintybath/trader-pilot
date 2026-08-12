"""
journal/store.py

Paper-trading log -- every time the rule engine fires a BUY or SELL, the
entry price, stop, target, and full explanation are written here so past
signals can be reviewed later and checked against what actually happened.
Backed by Supabase Postgres via the `supabase` REST client (PostgREST) --
see supabase/migrations/0001_init.sql for the `signals` / `trade_events`
schema, which must be run once in the Supabase SQL Editor before this module
can do anything.

No real trades, no broker connection -- this file only ever reads/writes
rows in a Postgres table it owns. It never sends an order anywhere.
"""

from supabase import Client

from supabase_client import get_client


def connect() -> Client:
    """Returns the shared Supabase client. Kept as a function (rather than
    importing get_client directly everywhere) so callers -- the FastAPI
    server via server/deps.py, the CLI via cli.py -- have one obvious entry
    point, the same role sqlite3's connect() used to play."""
    return get_client()


def log_signal(
    conn: Client,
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

    trend_at_entry (optional) records the trend classification true at the
    moment of logging, read later by journal/trade_manager.py's
    thesis_status() to notice if it has since flipped against the position.
    """
    row = {
        "timestamp": timestamp,
        "ticker": ticker,
        "signal_type": signal_type,
        "entry_price": entry_price,
        "stop_price": stop_price,
        "original_stop_price": stop_price,
        "target_price": target_price,
        "rule_fired": rule_fired,
        "explanation": explanation,
        "status": "OPEN",
        "trend_at_entry": trend_at_entry,
    }
    result = conn.table("signals").insert(row).execute()
    return result.data[0]["id"]


def get_open_trades(conn: Client, ticker: str | None = None) -> list[dict]:
    """All trades still awaiting a stop/target outcome, optionally filtered
    to one ticker."""
    query = conn.table("signals").select("*").eq("status", "OPEN")
    if ticker is not None:
        query = query.eq("ticker", ticker)
    return query.order("timestamp").execute().data


def get_all_trades(conn: Client, ticker: str | None = None) -> list[dict]:
    """Every trade ever logged (any status), newest first -- used for the
    performance summary report."""
    query = conn.table("signals").select("*")
    if ticker is not None:
        query = query.eq("ticker", ticker)
    return query.order("timestamp", desc=True).execute().data


def get_trade(conn: Client, trade_id: int) -> dict | None:
    """One trade by id, or None if it doesn't exist."""
    rows = conn.table("signals").select("*").eq("id", trade_id).limit(1).execute().data
    return rows[0] if rows else None


def signal_already_logged(conn: Client, ticker: str, timestamp: str) -> bool:
    """
    True if a signal has already been logged for this exact ticker and
    candle timestamp. Guards against duplicate rows if the CLI is re-run
    more than once against the same still-forming candle (yfinance keeps
    updating the most recent candle's OHLC in real time until it closes).
    """
    rows = (
        conn.table("signals")
        .select("id")
        .eq("ticker", ticker)
        .eq("timestamp", timestamp)
        .limit(1)
        .execute()
        .data
    )
    return len(rows) > 0


def update_outcome(
    conn: Client,
    trade_id: int,
    status: str,
    outcome_timestamp: str,
    outcome_price: float,
) -> None:
    """Mark a trade closed with its outcome ('HIT_TARGET' or 'HIT_STOP')."""
    conn.table("signals").update(
        {"status": status, "outcome_timestamp": outcome_timestamp, "outcome_price": outcome_price}
    ).eq("id", trade_id).execute()


def update_stop_price(conn: Client, trade_id: int, new_stop_price: float) -> None:
    """Move a trade's LIVE stop (e.g. to breakeven). original_stop_price is
    untouched, so R (initial risk) can still be computed correctly later."""
    conn.table("signals").update({"stop_price": new_stop_price}).eq("id", trade_id).execute()


def log_trade_event(
    conn: Client,
    trade_id: int,
    event_type: str,
    timestamp: str,
    price: float,
    position_pct: float | None,
    explanation: str,
) -> int:
    """Record an in-trade management action ('MOVE_STOP_TO_BREAKEVEN' or
    'SCALE_OUT') against an open trade. Returns the new event's row id."""
    row = {
        "trade_id": trade_id,
        "event_type": event_type,
        "timestamp": timestamp,
        "price": price,
        "position_pct": position_pct,
        "explanation": explanation,
    }
    result = conn.table("trade_events").insert(row).execute()
    return result.data[0]["id"]


def get_trade_events(conn: Client, trade_id: int) -> list[dict]:
    """All trade-management events logged for one trade, oldest first."""
    return (
        conn.table("trade_events")
        .select("*")
        .eq("trade_id", trade_id)
        .order("timestamp")
        .execute()
        .data
    )


def trade_event_exists(conn: Client, trade_id: int, event_type: str) -> bool:
    """
    True if `event_type` has already been logged for this trade, ever.
    Each event type is a one-time state transition (a trade's stop moves to
    breakeven once, scales out once) -- this is the idempotency guard that
    stops journal/trade_manager.py from re-triggering the same action on a
    later candle, or on a repeat CLI run over the same data.
    """
    rows = (
        conn.table("trade_events")
        .select("id")
        .eq("trade_id", trade_id)
        .eq("event_type", event_type)
        .limit(1)
        .execute()
        .data
    )
    return len(rows) > 0
