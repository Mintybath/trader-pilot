"""
journal/trade_manager.py

Once a signal is logged as an OPEN paper position, this decides what (if
anything) should happen to it as each new candle closes: hold, move the
stop to breakeven, take partial profit ("scale out"), or exit fully. Like
signals/rules.py, every decision is a plain, fixed threshold check -- no
weighting or scoring -- so it can be read top to bottom and verified by
hand.

Everything here is checked in terms of "R" (R-multiple): R is the amount
originally risked on the trade (the distance from entry to the ORIGINAL
stop). Measuring progress in R rather than raw price or percentage makes
the same thresholds apply consistently regardless of how expensive the
stock is or how tight the initial stop was.
"""

from dataclasses import dataclass

from config import BREAKEVEN_TRIGGER_R, SCALE_OUT_TRIGGER_PCT_TO_TARGET


@dataclass
class TradeAction:
    """
    The full, inspectable output of one decide() call.

    action : "HOLD", "MOVE_STOP_TO_BREAKEVEN", "SCALE_OUT", or "FULL_EXIT"
    price  : the price associated with the action (the new stop for a
             breakeven move, the candle's close for a scale-out, the stop
             or target level for a full exit), or None for HOLD.
    values : every number the decision was based on, so an explanation can
             quote the actual figures rather than just the verdict.
    """

    action: str
    price: float | None
    values: dict


def decide(
    trade: dict,
    already_breakeven: bool,
    already_scaled_out: bool,
    candle,
    best_favorable_price: float,
) -> TradeAction:
    """
    Decide the action for ONE candle of an OPEN trade.

    Parameters
    ----------
    trade : dict (a `signals` row) with at least signal_type, entry_price,
        stop_price (the LIVE stop -- may already sit at breakeven),
        original_stop_price (fixed, used to compute R), target_price
        (fixed -- this tool doesn't trail targets).
    already_breakeven, already_scaled_out : bool
        Whether MOVE_STOP_TO_BREAKEVEN / SCALE_OUT have already fired at
        some earlier point in this trade's history (from
        journal.store.trade_event_exists) -- each is a one-time
        transition, not something that re-fires every candle.
    candle : a pandas row with High, Low, Close for this candle.
    best_favorable_price : the best price reached in the trade's favor
        across ALL candles up to and including this one (a running
        high-water mark the caller maintains across the chronological
        walk) -- the high for a BUY, the low for a SELL.

    Priority: FULL_EXIT > MOVE_STOP_TO_BREAKEVEN > SCALE_OUT > HOLD. A
    candle that closes the trade doesn't also get a breakeven/scale-out
    action on the same candle -- there's no open trade left to manage.
    """
    is_buy = trade["signal_type"] == "BUY"
    entry = trade["entry_price"]
    live_stop = trade["stop_price"]
    original_stop = trade["original_stop_price"]
    target = trade["target_price"]

    if is_buy:
        hit_stop = candle["Low"] <= live_stop
        hit_target = candle["High"] >= target
    else:
        hit_stop = candle["High"] >= live_stop
        hit_target = candle["Low"] <= target

    if hit_stop or hit_target:
        # Same conservative tie-break as the original stop/target evaluator:
        # if a single candle touches both, assume the stop was hit first.
        price = live_stop if hit_stop else target
        return TradeAction(
            action="FULL_EXIT",
            price=price,
            values={"hit_stop": hit_stop, "hit_target": hit_target},
        )

    initial_r = abs(entry - original_stop)
    target_distance = abs(target - entry)
    favorable_excursion = (best_favorable_price - entry) if is_buy else (entry - best_favorable_price)

    excursion_r = favorable_excursion / initial_r if initial_r else 0.0
    pct_to_target = favorable_excursion / target_distance if target_distance else 0.0

    values = {
        "favorable_excursion": favorable_excursion,
        "excursion_r": excursion_r,
        "pct_to_target": pct_to_target,
        "best_favorable_price": best_favorable_price,
        "initial_r": initial_r,
    }

    if not already_breakeven and excursion_r >= BREAKEVEN_TRIGGER_R:
        return TradeAction(action="MOVE_STOP_TO_BREAKEVEN", price=entry, values=values)

    if not already_scaled_out and pct_to_target >= SCALE_OUT_TRIGGER_PCT_TO_TARGET:
        # float(...): candle["Close"] can be a numpy scalar (pandas dtype
        # depends on the data pulled) -- sqlite3 doesn't know how to adapt
        # numpy types and silently stores them as raw BLOB bytes instead of
        # a number, so this is normalized to a native Python float before
        # it can ever reach journal/store.py.
        return TradeAction(action="SCALE_OUT", price=float(candle["Close"]), values=values)

    return TradeAction(action="HOLD", price=None, values=values)


def thesis_status(trade: dict, current_trend: str | None) -> dict:
    """
    The Live Trade Assistant: a plain-English, PURELY INFORMATIONAL read of
    whether an open trade's original trend context still holds. This is
    NEVER a new exit rule -- decide() above remains the only thing that can
    close a trade or move its stop; this function only describes, it never
    acts, preserving the existing, deliberate "no trend-reversal auto-exit"
    limitation.

    Compares `trade["trend_at_entry"]` (structure.swings.classify_trend's
    reading at the moment this trade was logged -- only present for trades
    logged after this feature shipped) against `current_trend` (the SAME
    classification, freshly computed now). Returns
    `{"status": "improving" | "weakening" | "unchanged" | "unknown",
      "reasons": [str, ...]}`.
    """
    entry_trend = trade.get("trend_at_entry")
    if entry_trend is None or current_trend is None:
        return {
            "status": "unknown",
            "reasons": [
                "Trend context at entry isn't available for this trade (it was logged before this "
                "feature shipped, or current market data couldn't be read) -- nothing to compare."
            ],
        }

    is_buy = trade["signal_type"] == "BUY"
    favorable = "uptrend" if is_buy else "downtrend"
    unfavorable = "downtrend" if is_buy else "uptrend"

    if current_trend == unfavorable:
        return {
            "status": "weakening",
            "reasons": [
                f"Trend structure has moved to a {current_trend} since entry (was {entry_trend}) -- "
                f"directly against this {trade['signal_type']} position."
            ],
        }

    if current_trend == favorable:
        if entry_trend != favorable:
            return {
                "status": "improving",
                "reasons": [
                    f"Trend structure has strengthened to a {current_trend} since entry (was {entry_trend}) "
                    f"-- now confirming this {trade['signal_type']} position."
                ],
            }
        return {
            "status": "unchanged",
            "reasons": [f"Trend structure remains {current_trend}, consistent with entry."],
        }

    # current_trend is neither the favorable nor unfavorable direction
    # (range or insufficient_data) -- not a reversal, but momentum has
    # cooled if the entry itself was directional.
    if entry_trend == favorable:
        return {
            "status": "weakening",
            "reasons": [
                f"Trend structure has cooled from {entry_trend} at entry to {current_trend} now -- momentum "
                f"backing this {trade['signal_type']} position has stalled, though it hasn't reversed outright."
            ],
        }
    return {
        "status": "unchanged",
        "reasons": [f"Trend structure is {current_trend}, the same general state as at entry ({entry_trend})."],
    }
