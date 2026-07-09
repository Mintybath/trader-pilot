"""
risk/management.py

The in-trade management PLAN, computed up front so the trader knows -- at
entry -- exactly what will happen later. The numbers use the very same
thresholds journal/trade_manager.py acts on (BREAKEVEN_TRIGGER_R,
SCALE_OUT_TRIGGER_PCT_TO_TARGET, SCALE_OUT_POSITION_PCT from config.py), so
what this plan predicts is what the trade manager will actually do to the
paper trade -- one set of rules, two views of it.
"""

from config import (
    BREAKEVEN_TRIGGER_R,
    SCALE_OUT_POSITION_PCT,
    SCALE_OUT_TRIGGER_PCT_TO_TARGET,
    TRAIL_ATR_MULT,
)


def management_plan(
    direction: str,
    entry_price: float,
    stop_price: float,
    target_price: float,
    atr_value: float | None,
) -> dict:
    """
    {"breakeven_trigger": price at which the stop moves to entry,
     "scale_out_trigger": price where SCALE_OUT_POSITION_PCT comes off,
     "scale_out_pct": that fraction,
     "trailing": {"method", "distance", "note"}|None,
     "steps": ordered human-readable plan}
    """
    if direction not in ("BUY", "SELL"):
        raise ValueError(f"direction must be 'BUY' or 'SELL', got {direction!r}")

    r = abs(entry_price - stop_price)
    sign = 1 if direction == "BUY" else -1

    breakeven_trigger = entry_price + sign * BREAKEVEN_TRIGGER_R * r
    scale_out_trigger = entry_price + sign * SCALE_OUT_TRIGGER_PCT_TO_TARGET * abs(target_price - entry_price)

    trailing = None
    if atr_value is not None:
        trailing = {
            "method": "atr",
            "distance": TRAIL_ATR_MULT * atr_value,
            "note": (
                f"After breakeven, a {TRAIL_ATR_MULT} x ATR ({TRAIL_ATR_MULT * atr_value:.2f}) trail keeps the stop "
                "one 'abnormal move' behind price -- close enough to protect gains, far enough to survive noise."
            ),
        }

    steps = [
        f"Enter at {entry_price:.2f} with the stop at {stop_price:.2f} (risk per share: {r:.2f}).",
        f"At {breakeven_trigger:.2f} ({BREAKEVEN_TRIGGER_R:g}R in favor) the stop moves to entry -- "
        "the trade can no longer become a loss.",
        f"At {scale_out_trigger:.2f} ({SCALE_OUT_TRIGGER_PCT_TO_TARGET:.0%} of the way to target) "
        f"{SCALE_OUT_POSITION_PCT:.0%} of the position comes off; the rest runs to {target_price:.2f}.",
    ]
    if trailing:
        steps.append(trailing["note"])

    return {
        "breakeven_trigger": breakeven_trigger,
        "scale_out_trigger": scale_out_trigger,
        "scale_out_pct": SCALE_OUT_POSITION_PCT,
        "trailing": trailing,
        "initial_r": r,
        "steps": steps,
    }
