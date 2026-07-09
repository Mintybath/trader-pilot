"""
journal/evaluator.py

Walks every OPEN paper trade candle-by-candle through freshly-pulled data,
letting journal.trade_manager decide what should happen on each candle:
hold, move the stop to breakeven, scale out part of the position, or exit
fully. This never touches a real account -- it only reads the same OHLCV
data data/fetch.py already pulled.
"""

import sqlite3

import pandas as pd

from config import SCALE_OUT_POSITION_PCT
from journal.store import (
    get_open_trades,
    log_trade_event,
    trade_event_exists,
    update_outcome,
    update_stop_price,
)
from journal.trade_manager import decide
from signals.explain import GlossaryTracker, explain_trade_action


def evaluate_open_trades(
    conn: sqlite3.Connection, ticker: str, df: pd.DataFrame, glossary: GlossaryTracker
) -> tuple[list[dict], list[dict]]:
    """
    Walk every OPEN trade on `ticker` candle-by-candle (in chronological
    order) through `df`, applying journal.trade_manager's decision at each
    step: hold, move the stop to breakeven, scale out, or exit fully.

    This replays each trade's *entire* candle history since entry from
    scratch on every call, rather than resuming from some saved "current
    position" state. Two reasons:
      1. Correctness: in-trade decisions are order-dependent -- a stop
         already moved to breakeven on candle N must be checked against on
         candle N+1, not the original stop. A single "did it ever touch
         the original stop/target" scan (the old approach) can't capture
         that interleaving.
      2. Idempotency on repeat runs: because the replay is deterministic
         given the same trade + candle history, running this twice over
         the same data reproduces the exact same sequence of decisions.
         journal.store.trade_event_exists stops any already-applied action
         from being logged a second time -- the same pattern
         signal_already_logged uses for entry signals, just applied to
         in-trade events instead.

    Returns
    -------
    (closed, actions) :
        closed  : trades fully closed by this call -- dicts with status
                  ('HIT_TARGET' or 'HIT_STOP'), outcome_timestamp, and
                  outcome_price set.
        actions : in-trade management actions applied by this call, each
                  {"ticker", "trade_id", "action", "explanation"} -- for
                  the caller (cli.py) to print.
    """
    open_trades = get_open_trades(conn, ticker=ticker)
    closed = []
    actions = []

    for trade in open_trades:
        entry_ts = pd.Timestamp(trade["timestamp"])
        subsequent_candles = df[df.index > entry_ts]
        if subsequent_candles.empty:
            continue

        already_breakeven = trade_event_exists(conn, trade["id"], "MOVE_STOP_TO_BREAKEVEN")
        already_scaled_out = trade_event_exists(conn, trade["id"], "SCALE_OUT")
        is_buy = trade["signal_type"] == "BUY"
        best_favorable_price = trade["entry_price"]
        live_trade = dict(trade)  # local copy -- stop_price updates as we walk forward

        for timestamp, candle in subsequent_candles.iterrows():
            best_favorable_price = (
                max(best_favorable_price, candle["High"]) if is_buy else min(best_favorable_price, candle["Low"])
            )

            action = decide(live_trade, already_breakeven, already_scaled_out, candle, best_favorable_price)

            if action.action == "FULL_EXIT":
                status = "HIT_STOP" if action.values["hit_stop"] else "HIT_TARGET"
                update_outcome(conn, trade["id"], status, timestamp.isoformat(), action.price)
                closed.append(
                    {**trade, "status": status, "outcome_timestamp": timestamp.isoformat(), "outcome_price": action.price}
                )
                break  # trade is closed -- stop walking its remaining candles

            if action.action == "MOVE_STOP_TO_BREAKEVEN":
                update_stop_price(conn, trade["id"], action.price)
                explanation = explain_trade_action(ticker, action, glossary)
                log_trade_event(
                    conn, trade["id"], "MOVE_STOP_TO_BREAKEVEN", timestamp.isoformat(), action.price, None, explanation
                )
                actions.append(
                    {"ticker": ticker, "trade_id": trade["id"], "action": "MOVE_STOP_TO_BREAKEVEN", "explanation": explanation}
                )
                already_breakeven = True
                live_trade["stop_price"] = action.price  # keep the local walk in sync

            elif action.action == "SCALE_OUT":
                explanation = explain_trade_action(ticker, action, glossary)
                log_trade_event(
                    conn,
                    trade["id"],
                    "SCALE_OUT",
                    timestamp.isoformat(),
                    action.price,
                    SCALE_OUT_POSITION_PCT * 100,
                    explanation,
                )
                actions.append(
                    {"ticker": ticker, "trade_id": trade["id"], "action": "SCALE_OUT", "explanation": explanation}
                )
                already_scaled_out = True

            # HOLD: nothing to record, continue to the next candle

    return closed, actions
