"""
cli.py

Command-line entry point: `python cli.py report`

For each ticker in the watchlist (plus NIFTY as market-backdrop context),
pipeline.py does the actual work (fetch, indicators, structure, rules,
explanation, journal) -- this file only formats that structured result into
terminal text. See pipeline.py for the full sequence.

No live trading, no broker connection: this only ever prints to your
terminal and writes to the Supabase-backed journal (see
supabase_client.py -- SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be
set in the environment, and supabase/migrations/0001_init.sql run once in
the Supabase SQL Editor, before this will work).
"""

import argparse
import sys

from config import INDEX_TICKER, WATCHLIST
from journal.store import connect, get_all_trades
from pipeline import get_index_snapshot, get_ticker_snapshot
from signals.explain import GlossaryTracker
from userdata.store import ensure_schema


def _format_levels(levels: dict) -> tuple[str, str]:
    support = ", ".join(f"{p:.2f}" for p in levels["support"]) or "none found yet"
    resistance = ", ".join(f"{p:.2f}" for p in levels["resistance"]) or "none found yet"
    return support, resistance


def process_index(ticker: str) -> str:
    """Format an IndexSnapshot (see pipeline.py) as the market-backdrop
    line for NIFTY: trend and nearest support/resistance, no signal."""
    snap = get_index_snapshot(ticker)
    if snap.error:
        return f"{ticker}: {snap.error}\n"

    support, resistance = _format_levels(snap.levels)
    return (
        f"{ticker} (market backdrop, no trade signals -- index has no traded volume) -> "
        f"price {snap.current_price:.2f}, trend: {snap.trend.replace('_', ' ')}, "
        f"support: {support}, resistance: {resistance}\n"
    )


def process_ticker(conn, ticker: str, glossary: GlossaryTracker) -> str:
    """Format a TickerSnapshot (see pipeline.py) as the printable report
    section for one watchlist stock."""
    snap = get_ticker_snapshot(conn, ticker, glossary)
    if snap.error:
        return f"{ticker}: {snap.error}\n"

    closed_lines = ""
    for trade in snap.closed_trades:
        closed_lines += (
            f"  [journal] {ticker} {trade['signal_type']} from {trade['timestamp']} "
            f"closed: {trade['status']} at {trade['outcome_price']:.2f}\n"
        )
    for action in snap.trade_actions:
        closed_lines += f"  [trade manager] {action['explanation']}\n"

    text = snap.explanation

    if snap.already_logged:
        text += "\n\n(Already logged this candle's signal in an earlier run -- not duplicating.)"
    elif snap.newly_logged:
        text += (
            f"\n\nLogged to paper trade journal: entry {snap.current_price:.2f}, "
            f"stop {snap.stop_target['stop']:.2f}, target {snap.stop_target['target']:.2f}. "
            f"{snap.stop_target['note']}"
        )
    elif snap.blocked_reason:
        text += f"\n\n{snap.blocked_reason}"

    return closed_lines + text + "\n"


def print_summary(conn) -> None:
    """Print a summary of every signal ever logged: how many are open, and
    of the closed ones, how many hit target vs. stop."""
    trades = get_all_trades(conn)
    if not trades:
        print("No signals logged yet.")
        return

    open_count = sum(1 for t in trades if t["status"] == "OPEN")
    hit_target = sum(1 for t in trades if t["status"] == "HIT_TARGET")
    hit_stop = sum(1 for t in trades if t["status"] == "HIT_STOP")
    closed_count = hit_target + hit_stop

    print(f"Logged signals: {len(trades)} total -- {open_count} open, {closed_count} closed.")
    if closed_count:
        win_rate = hit_target / closed_count * 100
        print(f"Of closed trades: {hit_target} hit target, {hit_stop} hit stop -> {win_rate:.0f}% win rate.")
        print(
            "(Win rate alone doesn't tell the whole story -- a system that wins 40% of the "
            "time but wins big and loses small can still be profitable, and vice versa. "
            "Treat this as a rough sanity check, not a verdict on the rules.)"
        )

    print("\nRecent signals:")
    for t in trades[:10]:
        outcome = t["status"] if t["status"] == "OPEN" else f"{t['status']} @ {t['outcome_price']:.2f}"
        print(f"  {t['timestamp']}  {t['ticker']:<14} {t['signal_type']:<4} entry {t['entry_price']:.2f} -> {outcome}")


def report() -> None:
    conn = connect()
    ensure_schema(conn)
    glossary = GlossaryTracker()

    print(f"=== Trader Pilot report -- {INDEX_TICKER} + {len(WATCHLIST)} watchlist tickers ===")
    print("(Paper only. Data is free/delayed ~15-20 min via yfinance -- fine for testing signal logic, not for live trading.)\n")

    print(process_index(INDEX_TICKER))
    print("-" * 80)

    for ticker in WATCHLIST:
        print(process_ticker(conn, ticker, glossary))
        print("-" * 80)

    print("\n=== Paper trade journal summary ===")
    print_summary(conn)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trader Pilot -- local, rule-based intraday signal tutor (paper only, no broker, no real trades)."
    )
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser(
        "report", help="Fetch fresh data, show current signals with explanations, and summarize past performance"
    )

    args = parser.parse_args()

    if args.command in (None, "report"):
        report()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
