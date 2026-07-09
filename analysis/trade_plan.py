"""
analysis/trade_plan.py

Entry / stop / three targets / risk-reward / expected holding time /
invalidations -- the actionable half of an analysis. Pure functions over
already-computed values; the recommended stop comes from risk/stops.py and
targets come from actual structure (structure/levels.py's resistance and
support ladder), falling back to R-multiples ONLY when structure runs out,
and saying so.
"""

import pandas as pd

from structure.levels import nearest_levels

R_MULTIPLE_FALLBACKS = (1.5, 2.5, 3.5)  # used only past the last real level
TARGET_COUNT = 3


def build_targets(direction: str, entry_price: float, df: pd.DataFrame, stop_price: float) -> list[dict]:
    """
    Up to TARGET_COUNT targets, nearest first. Structure-based ones cite
    their level; fallbacks cite their R-multiple. Levels closer than 0.25R
    are skipped -- a "target" inside a quarter of the risk isn't a trade.

      {"price", "basis", "rr" (reward:risk vs the recommended stop),
       "structural": bool}
    """
    risk = abs(entry_price - stop_price)
    if risk == 0:
        return []

    levels = nearest_levels(df, entry_price, count=TARGET_COUNT)
    ladder = levels["resistance"] if direction == "BUY" else levels["support"]
    sign = 1 if direction == "BUY" else -1

    targets = []
    for level in ladder:
        reward = sign * (level - entry_price)
        if reward < 0.25 * risk:
            continue
        targets.append(
            {
                "price": float(level),
                "basis": f"{'resistance' if direction == 'BUY' else 'support'} level at {level:.2f} (confirmed swing)",
                "rr": reward / risk,
                "structural": True,
            }
        )

    for r_mult in R_MULTIPLE_FALLBACKS:
        if len(targets) >= TARGET_COUNT:
            break
        price = entry_price + sign * r_mult * risk
        # Keep the ladder monotonic: a fallback must extend past the last target.
        if targets and (sign * (price - targets[-1]["price"])) <= 0:
            continue
        targets.append(
            {
                "price": price,
                "basis": f"{r_mult:g}R projection -- no further structure on this side; flagged as non-structural",
                "rr": r_mult,
                "structural": False,
            }
        )

    return targets[:TARGET_COUNT]


def expected_holding_time(entry_price: float, first_target: float | None, atr_value: float | None, interval_minutes: int) -> dict | None:
    """
    Honest estimate: distance to T1 divided by ATR (the typical per-candle
    move) gives candles-to-target if price walks there at its usual pace;
    scaled to hours by the candle interval. An estimate of pace, not a
    prediction of arrival.
    """
    if first_target is None or atr_value is None or atr_value <= 0:
        return None
    candles = abs(first_target - entry_price) / atr_value
    minutes = candles * interval_minutes
    return {
        "candles": round(candles, 1),
        "hours": round(minutes / 60, 1),
        "note": (
            f"~{candles:.0f} candles (~{minutes / 60:.1f}h of market time) to reach T1 at the current ATR pace "
            f"({atr_value:.2f}/candle). A pace estimate, not a promise of arrival."
        ),
    }


def invalidations(direction: str, stops_result: dict, structure_events: list[dict], df: pd.DataFrame) -> list[str]:
    """
    Concrete, checkable statements that would void the analysis -- each
    tied to a specific computed level.
    """
    out = []
    sign_word = "below" if direction == "BUY" else "above"

    swing = stops_result["candidates"].get("swing")
    if swing:
        out.append(
            f"A close {sign_word} {swing['price']:.2f} breaks the swing structure this plan depends on."
        )

    ema_slow = df["ema_slow"].iloc[-1] if "ema_slow" in df.columns else None
    if ema_slow is not None and pd.notna(ema_slow):
        out.append(f"A close {sign_word} the slow EMA ({float(ema_slow):.2f}) removes the trend argument.")

    if structure_events:
        against = "bearish" if direction == "BUY" else "bullish"
        out.append(
            f"A fresh {against} change of character (a close through the most recent protected swing) "
            "flips the structure bias against this trade."
        )

    vol = df["vol_ratio"].iloc[-1] if "vol_ratio" in df.columns else None
    if vol is not None and pd.notna(vol):
        out.append(
            "If follow-through candles print on shrinking volume, the participation argument "
            f"(currently {float(vol):.1f}x average) is failing."
        )

    return out
