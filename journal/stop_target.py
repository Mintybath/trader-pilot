"""
journal/stop_target.py

Turns a fired BUY/SELL signal into a concrete stop-loss and target price
for the paper trade log, using the nearest support/resistance levels from
structure/levels.py rather than an arbitrary fixed percentage.

For a BUY: the stop sits just below the nearest support (support is a
level where price has stopped falling before -- if it falls through
anyway, that "floor" has failed, which is the point to admit the trade was
wrong and exit). The target is the nearest resistance above entry (a level
price has struggled to clear before, and a reasonable place to expect
selling pressure again).

For a SELL, it's the exact mirror: resistance becomes the stop, support
becomes the target.

If no level exists on one side (rare -- e.g. very early in a session
before many swings have formed), a fixed percentage fallback is used
instead, and that's recorded explicitly so it's never silently confused
with a structure-based stop/target.
"""

from config import FALLBACK_STOP_PCT, FALLBACK_TARGET_PCT, LEVEL_BUFFER_PCT


def compute_stop_target(signal_type: str, entry_price: float, levels: dict) -> dict:
    """
    Parameters
    ----------
    signal_type : "BUY" or "SELL"
    entry_price : float, the price the signal fired at (usually the latest
        Close), assumed to be the same current_price used to compute
        `levels` (so support < entry_price < resistance already holds).
    levels : dict from structure.levels.nearest_levels(), with "support"
        and "resistance" lists (nearest first, possibly empty).

    Returns
    -------
    dict with keys:
        stop, target      : float prices for the paper trade log
        used_fallback      : bool, True if a fixed-percentage fallback was
                              used instead of a structure-based level
        note                : str, always explains which method was used
    """
    if signal_type not in ("BUY", "SELL"):
        raise ValueError(f"signal_type must be 'BUY' or 'SELL', got {signal_type!r}")

    support = levels["support"][0] if levels["support"] else None
    resistance = levels["resistance"][0] if levels["resistance"] else None
    used_fallback = support is None or resistance is None

    if signal_type == "BUY":
        stop = support * (1 - LEVEL_BUFFER_PCT) if support is not None else entry_price * (1 - FALLBACK_STOP_PCT)
        target = resistance if resistance is not None else entry_price * (1 + FALLBACK_TARGET_PCT)
    else:  # SELL
        stop = resistance * (1 + LEVEL_BUFFER_PCT) if resistance is not None else entry_price * (1 + FALLBACK_STOP_PCT)
        target = support if support is not None else entry_price * (1 - FALLBACK_TARGET_PCT)

    if used_fallback:
        note = (
            f"Not enough support/resistance levels found nearby yet, so a fixed "
            f"{FALLBACK_STOP_PCT:.1%} stop / {FALLBACK_TARGET_PCT:.1%} target was used "
            "instead of a structure-based one."
        )
    else:
        note = "Stop and target are based on the nearest support/resistance levels."

    return {"stop": stop, "target": target, "used_fallback": used_fallback, "note": note}
