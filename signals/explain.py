"""
signals/explain.py

Turns a RuleResult (see signals/rules.py) plus market-structure context
(trend, support/resistance) into plain-English text a complete beginner can
follow: which rule fired (or didn't) and why, what each indicator value
means, and what the combination is telling you.

Terms are defined inline the first couple of times they appear in a report
run (tracked by GlossaryTracker) -- after that the explanation assumes
you've seen the definition and just states the number, since re-reading the
same paragraph on ticker #5 of a 6-ticker report would get tedious fast.
"""

from dataclasses import dataclass, field

from config import (
    BREAKEVEN_TRIGGER_R,
    RSI_BEARISH_CROSS,
    RSI_BULLISH_CROSS,
    SCALE_OUT_POSITION_PCT,
)
from journal.trade_manager import TradeAction
from signals.rules import RuleResult

GLOSSARY = {
    "rsi": (
        "RSI (Relative Strength Index) measures whether a stock has been bought or "
        "sold aggressively over its recent candles, on a scale of 0-100. Above ~70 is "
        "traditionally read as 'overbought' (may be due for a pullback), below ~30 as "
        "'oversold' (may be due for a bounce)."
    ),
    "vwap": (
        "VWAP (Volume Weighted Average Price) is the average price a stock has traded "
        "at so far today, weighted by how much volume traded at each price. Price "
        "above VWAP suggests buyers have been in control today; below suggests "
        "sellers have."
    ),
    "macd": (
        "MACD compares a fast-moving average of price to a slower one. When the fast "
        "one pulls above the slow one's own signal line, it's a sign short-term "
        "momentum is turning bullish; below is the opposite."
    ),
    "volume_ratio": (
        "Volume ratio compares how many shares traded in this candle to the recent "
        "average. Above 1.0 means more shares changed hands than usual -- a move "
        "backed by higher-than-normal participation is generally considered more "
        "meaningful than the same move on quiet volume."
    ),
    "trend": (
        "Trend describes the bigger-picture direction: an 'uptrend' is a series of "
        "higher highs and higher lows, a 'downtrend' is lower highs and lower lows, "
        "and a 'range' is price bouncing between similar levels without a clear "
        "direction."
    ),
    "support_resistance": (
        "Support is a price level where a stock has stopped falling before (a "
        "'floor'); resistance is a level where it has stopped rising before (a "
        "'ceiling'). Traders often watch these levels because a price that reversed "
        "there once may do so again."
    ),
    "r_multiple": (
        "R (or 'R-multiple') measures a trade's progress relative to what was "
        "originally risked. If your risk was 5 (the distance from entry to your "
        "stop) and price has since moved 5 in your favor, that's '1R' of progress -- "
        "a simple way to compare how different trades are going regardless of the "
        "stock's price or how tight the stop was."
    ),
}

TREND_LABELS = {
    "uptrend": "an uptrend",
    "downtrend": "a downtrend",
    "range": "a range (no clear trend)",
    "insufficient_data": "not enough price history yet to call a trend",
}


@dataclass
class GlossaryTracker:
    """
    Tracks how many times each glossary term has been fully explained so
    far, so the first couple of mentions in a report run get the full
    plain-English definition and later ones get just the number, with no
    repeated definition.
    """

    max_full_explanations: int = 2
    _seen_counts: dict = field(default_factory=dict)

    def describe(self, term: str) -> str:
        """Return the glossary definition for `term` if it hasn't been
        shown `max_full_explanations` times yet, else an empty string."""
        count = self._seen_counts.get(term, 0)
        self._seen_counts[term] = count + 1
        if count < self.max_full_explanations:
            return GLOSSARY[term]
        return ""


def _rsi_cross_sentence(values: dict, direction: str, held: bool) -> str:
    threshold = RSI_BULLISH_CROSS if direction == "up" else RSI_BEARISH_CROSS
    word = "above" if direction == "up" else "below"
    verb = f"just crossed {word}" if held else f"has not freshly crossed {word}"
    return f"RSI {verb} {threshold} (was {values['rsi_prev']:.1f}, now {values['rsi']:.1f})."


def _vwap_sentence(values: dict, direction: str, held: bool) -> str:
    word = "above" if direction == "up" else "below"
    is_or_isnot = "is" if held else "is not"
    return f"Price ({values['close']:.2f}) {is_or_isnot} {word} VWAP ({values['vwap']:.2f})."


def _volume_sentence(values: dict, held: bool) -> str:
    if held:
        return (
            f"Volume is {values['vol_ratio']:.2f}x the recent average -- "
            "real participation behind this move."
        )
    return (
        f"Volume is only {values['vol_ratio']:.2f}x the recent average -- "
        "not elevated enough to count."
    )


def _macd_sentence(values: dict, direction: str, held: bool) -> str:
    comparator = "above" if direction == "up" else "below"
    is_or_isnot = "is" if held else "is not"
    return (
        f"MACD line ({values['macd_line']:.2f}) {is_or_isnot} {comparator} "
        f"its signal line ({values['signal_line']:.2f})."
    )


def _condition_items(conditions: dict, values: dict, direction: str) -> list[tuple[str, str]]:
    """Returns [(glossary_term, sentence), ...] for the 4 BUY-side
    (direction='up') or SELL-side (direction='down') conditions."""
    if direction == "up":
        return [
            ("rsi", _rsi_cross_sentence(values, "up", conditions["rsi_cross_up"])),
            ("vwap", _vwap_sentence(values, "up", conditions["above_vwap"])),
            ("volume_ratio", _volume_sentence(values, conditions["volume_elevated"])),
            ("macd", _macd_sentence(values, "up", conditions["macd_bullish"])),
        ]
    return [
        ("rsi", _rsi_cross_sentence(values, "down", conditions["rsi_cross_down"])),
        ("vwap", _vwap_sentence(values, "down", conditions["below_vwap"])),
        ("volume_ratio", _volume_sentence(values, conditions["volume_elevated"])),
        ("macd", _macd_sentence(values, "down", conditions["macd_bearish"])),
    ]


def _why_text(signal: str, trend: str, glossary: GlossaryTracker) -> str:
    direction = "bullish" if signal == "BUY" else "bearish"
    base = (
        f"Why this suggests {signal}: four independent checks -- fresh {direction} "
        "RSI momentum, price on the right side of today's average, extra volume "
        "behind the move, and MACD confirming -- all point the same direction at "
        "once. Any single one alone would be weak evidence; four agreeing together "
        "is a stronger case (though never a guarantee)."
    )

    trend_def = glossary.describe("trend")
    trend_label = TREND_LABELS[trend]

    if trend == "uptrend" and signal == "SELL":
        note = f" Worth noting: the broader trend here is still {trend_label}, so this SELL would be trading against the bigger picture -- higher risk."
    elif trend == "downtrend" and signal == "BUY":
        note = f" Worth noting: the broader trend here is still {trend_label}, so this BUY would be trading against the bigger picture -- higher risk."
    elif trend in ("uptrend", "downtrend"):
        note = f" This also lines up with the broader {trend_label}, which adds some confidence."
    else:
        note = f" The broader market structure here is {trend_label}, so there isn't a strong trend backing this either way -- lean on the signal itself."

    if trend_def:
        note += f" {trend_def}"

    return base + note


def _structure_text(ticker: str, trend: str, levels: dict, glossary: GlossaryTracker) -> str:
    sr_def = glossary.describe("support_resistance")
    trend_label = TREND_LABELS[trend]

    support = ", ".join(f"{p:.2f}" for p in levels["support"]) or "none found yet"
    resistance = ", ".join(f"{p:.2f}" for p in levels["resistance"]) or "none found yet"

    text = (
        f"Market structure: {ticker} is currently in {trend_label}. "
        f"Nearest support: {support}. Nearest resistance: {resistance}."
    )
    if sr_def:
        text += f" {sr_def}"
    return text


def explain(ticker: str, result: RuleResult, trend: str, levels: dict, glossary: GlossaryTracker) -> str:
    """
    Build the full plain-English explanation for one ticker's signal.

    Parameters
    ----------
    ticker : str
    result : RuleResult from signals.rules.evaluate()
    trend : str, one of the values structure.swings.classify_trend() returns
    levels : dict from structure.levels.nearest_levels()
    glossary : GlossaryTracker, shared across a whole report run so terms
        are only fully defined the first couple of *tickers* they show up
        for across the whole report, not once per ticker.
    """
    # A WAIT explanation mentions each term twice (once for the BUY case,
    # once for the SELL case) -- without deduping, that would burn through
    # the glossary's per-term budget twice as fast on a WAIT as on a BUY or
    # SELL. `already_shown` caps each term at one definition per ticker,
    # regardless of how many sentences within this explanation reference it.
    already_shown: set[str] = set()

    def describe_once(term: str) -> str:
        if term in already_shown:
            return ""
        already_shown.add(term)
        return glossary.describe(term)

    lines = [f"{ticker} -> {result.signal}", ""]

    if result.signal == "BUY":
        lines.append("All 4 conditions for a bullish signal fired on this candle:")
        for term, sentence in _condition_items(result.buy_conditions, result.values, "up"):
            lines.append(f"  - {sentence} {describe_once(term)}".rstrip())
        lines.append("")
        lines.append(_why_text("BUY", trend, glossary))

    elif result.signal == "SELL":
        lines.append("All 4 conditions for a bearish signal fired on this candle:")
        for term, sentence in _condition_items(result.sell_conditions, result.values, "down"):
            lines.append(f"  - {sentence} {describe_once(term)}".rstrip())
        lines.append("")
        lines.append(_why_text("SELL", trend, glossary))

    else:
        lines.append("No signal on this candle -- here's why neither side fired:")
        lines.append("  Bullish (BUY) case:")
        for term, sentence in _condition_items(result.buy_conditions, result.values, "up"):
            lines.append(f"    - {sentence} {describe_once(term)}".rstrip())
        lines.append("  Bearish (SELL) case:")
        for term, sentence in _condition_items(result.sell_conditions, result.values, "down"):
            lines.append(f"    - {sentence} {describe_once(term)}".rstrip())

    lines.append("")
    lines.append(_structure_text(ticker, trend, levels, glossary))

    return "\n".join(lines)


def explain_trade_action(ticker: str, action: TradeAction, glossary: GlossaryTracker) -> str:
    """
    Build a plain-English explanation for an in-trade management action
    from journal.trade_manager.decide() -- moving the stop to breakeven, or
    scaling out part of the position -- in the same teaching style and
    sharing the same GlossaryTracker as explain() for entry signals.

    Only meaningful for action.action in ("MOVE_STOP_TO_BREAKEVEN",
    "SCALE_OUT"): FULL_EXIT reuses the existing stop/target-hit reporting
    already in cli.py, and HOLD means nothing happened, so both return "".
    """
    if action.action == "MOVE_STOP_TO_BREAKEVEN":
        text = (
            f"{ticker}: stop moved to breakeven ({action.price:.2f}). Price has moved "
            f"{action.values['excursion_r']:.2f}R in this trade's favor -- once a trade "
            f"has moved at least {BREAKEVEN_TRIGGER_R:.1f}R in your favor, moving the "
            "stop to entry price means it can no longer turn into a loss, even if "
            "price reverses from here."
        )
    elif action.action == "SCALE_OUT":
        pct = SCALE_OUT_POSITION_PCT * 100
        text = (
            f"{ticker}: scaling out {pct:.0f}% of the position at {action.price:.2f}. "
            f"Price has covered {action.values['pct_to_target']:.0%} of the distance "
            "from entry to the original target -- taking partial profit here locks in "
            "some of the gain rather than risking giving it all back waiting for the "
            "full target."
        )
    else:
        return ""

    r_def = glossary.describe("r_multiple")
    if r_def:
        text += f" {r_def}"
    return text
