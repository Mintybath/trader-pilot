"""
risk/stops.py

The stop-loss engine: computes every stop candidate the plan calls for,
then recommends one -- with the rationale spelled out, never silently.

Candidates for a BUY (all mirrored for a SELL):
  atr     : entry - ATR_STOP_MULT * ATR          -- "outside normal noise"
  swing   : just below the last confirmed swing low -- "structure failed"
  support : journal/stop_target.compute_stop_target's stop -- the EXACT
            stop the paper journal itself uses (reused, not reimplemented)
  ema     : below the slow EMA -- "the trend reference broke"

Recommendation rule (mechanical, documented): among candidates that are at
least MIN_STOP_ATR_FRACTION * ATR away from entry (closer is inside noise
and gets stopped by randomness), pick the one CLOSEST to entry -- the
tightest stop that still has a structural or statistical reason to hold.
If none qualifies, fall back to the ATR stop.
"""

import pandas as pd

from config import ATR_STOP_MULT, MIN_STOP_ATR_FRACTION
from journal.stop_target import compute_stop_target
from structure_ext.swing_points import swing_points


def stop_candidates(
    direction: str,
    entry_price: float,
    df_enriched: pd.DataFrame,
    levels: dict,
    points: list[dict] | None = None,
) -> dict:
    """
    direction: "BUY" or "SELL". df_enriched must carry `atr` and `ema_slow`
    columns (indicators_ext.registry.enrich). Returns:
      {"candidates": {name: {"price", "distance", "basis"}},
       "recommended": name|None, "recommended_price": float,
       "atr": float|None, "note": str}
    """
    if direction not in ("BUY", "SELL"):
        raise ValueError(f"direction must be 'BUY' or 'SELL', got {direction!r}")

    last = df_enriched.iloc[-1]
    atr_value = float(last["atr"]) if pd.notna(last.get("atr")) else None
    ema_value = float(last["ema_slow"]) if pd.notna(last.get("ema_slow")) else None
    points = points if points is not None else swing_points(df_enriched)

    sign = -1 if direction == "BUY" else 1
    candidates: dict[str, dict] = {}

    def add(name: str, price: float | None, basis: str) -> None:
        if price is None:
            return
        # A BUY stop must be below entry, a SELL stop above -- a candidate
        # on the wrong side (e.g. EMA above a beaten-down entry) is not a stop.
        if (direction == "BUY" and price >= entry_price) or (direction == "SELL" and price <= entry_price):
            return
        candidates[name] = {"price": price, "distance": abs(entry_price - price), "basis": basis}

    if atr_value is not None:
        add(
            "atr",
            entry_price + sign * ATR_STOP_MULT * atr_value,
            f"{ATR_STOP_MULT} x ATR ({atr_value:.2f}) beyond entry -- outside one normal candle's noise",
        )

    swing_kind = "low" if direction == "BUY" else "high"
    swings = [p for p in points if p["kind"] == swing_kind]
    if swings:
        swing = swings[-1]
        buffer = 0.001 * swing["price"]
        add(
            "swing",
            swing["price"] + sign * buffer,
            f"just beyond the last confirmed swing {swing_kind} at {swing['price']:.2f} ({swing['time']})",
        )

    # The journal's own structure-based stop -- reused verbatim.
    journal_stop = compute_stop_target(direction, entry_price, levels)
    add(
        "support" if direction == "BUY" else "resistance",
        journal_stop["stop"],
        journal_stop["note"],
    )

    if ema_value is not None:
        add("ema", ema_value + sign * (0.001 * ema_value), f"beyond the slow EMA at {ema_value:.2f} -- the trend reference")

    recommended = None
    if candidates:
        min_distance = (MIN_STOP_ATR_FRACTION * atr_value) if atr_value else 0.0
        viable = {k: v for k, v in candidates.items() if v["distance"] >= min_distance}
        pool = viable or candidates
        recommended = min(pool, key=lambda k: pool[k]["distance"])
        note = (
            f"Recommended: the {recommended} stop at {pool[recommended]['price']:.2f} -- the tightest "
            f"candidate at least {MIN_STOP_ATR_FRACTION} ATR from entry"
            + ("" if viable else " (no candidate cleared the noise floor; using the nearest anyway, flagged)")
            + "."
        )
    else:
        note = "No valid stop candidate on the protective side of entry -- this alone argues against the trade."

    return {
        "candidates": candidates,
        "recommended": recommended,
        "recommended_price": candidates[recommended]["price"] if recommended else None,
        "atr": atr_value,
        "note": note,
    }
