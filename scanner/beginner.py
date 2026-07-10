"""
scanner/beginner.py

Beginner-friendly layer over an analysis result: "Explain Like I'm New"
(the four required questions -- what happened, why it matters, what to do,
what would invalidate it), a value-filled trade-plan checklist, and a
"Learn" glossary section.

Every sentence is bound to a value already on the AnalysisResult
TradeAnalysis displays -- this module composes plain-English phrasing, it
never invents a reason (same discipline as analysis/narrative.py). Term
definitions reuse signals.explain.GLOSSARY wherever a concept is already
defined there; only genuinely new concepts (breakout, pullback, ATR,
confidence score, ADX) get a definition here, never a duplicate.

Language discipline, enforced by construction: templates say "evidence
favors," "this setup meets the rules," "becomes invalid if" -- never "will
happen" or "guaranteed." This module and analysis/narrative.py are the
only two places that render trading language to a user, holding the same
rule.
"""

from analysis.engine import AnalysisResult
from signals.explain import GLOSSARY as _CORE_GLOSSARY

SCANNER_GLOSSARY = {
    "breakout": (
        "A breakout is when price pushes through a level it had previously struggled to clear "
        "(resistance) or hold above (support), especially when backed by higher-than-normal "
        "volume. The idea is that once enough buyers or sellers agree the level should break, the "
        "move can continue -- though it can also fail and reverse, which is why a stop-loss still "
        "matters even on a breakout."
    ),
    "pullback": (
        "A pullback is a short pause or dip within a larger trend -- price backing off toward a "
        "moving average or prior support before possibly continuing. Buying pullbacks in an "
        "uptrend is a common approach specifically because it avoids chasing price right after a "
        "big move."
    ),
    "atr": (
        "ATR (Average True Range) measures how much a stock typically moves in a single candle. "
        "It's used here to size stops and estimate pace: a stop placed closer than a typical move "
        "risks getting hit by ordinary noise, not a real reversal."
    ),
    "confidence_score": (
        "This score measures how much of the computed evidence agrees with the current read -- "
        "it is NOT a probability that a trade will be profitable. High agreement means many "
        "independent signals point the same way right now; it says nothing about what happens next."
    ),
    "adx": (
        "ADX measures how strongly a stock is trending, regardless of direction. A low ADX means "
        "price is drifting without much conviction either way; a higher one means there's a real, "
        "measurable trend underway."
    ),
    "chasing_price": (
        "Chasing means buying after a stock has already moved a lot, out of fear of missing out "
        "rather than because a rule was met. It tends to mean a worse entry price and a wider "
        "real-world stop distance than the setup started with -- which is why waiting for the "
        "actual entry zone, rather than jumping in mid-move, is part of the checklist."
    ),
}

_TREND_PHRASES = {
    "uptrend": "trending upward",
    "downtrend": "trending downward",
    "range": "moving sideways without a clear trend",
    "insufficient_data": "showing not enough history yet to call a trend",
}


def glossary_entry(term: str) -> str:
    """Look up a term's plain-English definition -- signals/explain.py's
    GLOSSARY first, this module's supplement second, empty string if
    neither has it (never fabricated)."""
    return _CORE_GLOSSARY.get(term) or SCANNER_GLOSSARY.get(term, "")


def explain_like_new(result: AnalysisResult) -> dict | None:
    """{'what_happened', 'why_it_matters', 'what_to_do',
    'what_would_invalidate_it'} -- the four required beginner questions,
    every sentence bound to a value on `result`."""
    if result.error or result.confluence is None or result.snapshot is None:
        return None

    conf = result.confluence
    snap = result.snapshot
    trend_phrase = _TREND_PHRASES.get(snap.trend, "showing an unclear trend")
    leaning = "buyers" if conf.bull_score >= conf.bear_score else "sellers"

    what_happened = (
        f"{result.ticker} is currently {trend_phrase}. The computed evidence right now favors "
        f"{leaning} ({conf.confidence}% agreement across the indicators checked, labeled "
        f"'{conf.confidence_band}')."
    )

    why_it_matters = (
        "A trend means buyers (or sellers) have consistently pushed the price in one direction "
        "over several sessions -- evidence of who has been in control recently, not a guarantee "
        "of what happens next. Volume matters alongside it because a move backed by "
        "higher-than-normal participation is generally considered more meaningful than the same "
        "move on quiet trading."
    )

    if conf.verdict in ("BUY", "SELL") and result.stops and result.stops.get("recommended_price") is not None:
        stop = result.stops["recommended_price"]
        first_target = result.targets[0]["price"] if result.targets else None
        what_to_do = (
            f"This setup meets your selected rules for a {conf.verdict}. If you choose to act on "
            f"it, the plan is entry near {snap.current_price:.2f}, a stop at {stop:.2f} "
            f"({result.stops.get('recommended', 'computed')} method)"
            + (f", and a first target at {first_target:.2f}." if first_target is not None else ".")
        )
    elif conf.verdict == "NO_TRADE":
        what_to_do = (
            "Current evidence favors standing aside entirely -- conditions here don't support a "
            "trade in either direction today. This is a valid outcome, not a missing answer."
        )
    else:
        what_to_do = (
            "No entry trigger has fired yet. The disciplined action is to keep watching for one, "
            "not to force a trade because a chart looks interesting."
        )

    if result.invalidation_list:
        what_would_invalidate = result.invalidation_list[0]
    else:
        what_would_invalidate = (
            "A meaningful change in trend direction, or a close through the nearest support or "
            "resistance level, would call this read into question."
        )

    return {
        "what_happened": what_happened,
        "why_it_matters": why_it_matters,
        "what_to_do": what_to_do,
        "what_would_invalidate_it": what_would_invalidate,
    }


def trade_plan_checklist(result: AnalysisResult) -> list[str]:
    """The 8-step checklist, value-filled where a plan exists. Returns []
    when there's no fired verdict to build a checklist around (WAIT/
    NO_TRADE/error) -- an empty checklist is honest; a generic one with no
    real numbers would not add anything a beginner could act on."""
    if result.error or result.confluence is None:
        return []
    if result.confluence.verdict not in ("BUY", "SELL"):
        return []
    if not result.stops or result.stops.get("recommended_price") is None:
        return []

    snap = result.snapshot
    stop = result.stops["recommended_price"]
    targets = result.targets
    steps = [
        f"Wait until price reaches the entry zone (near {snap.current_price:.2f}).",
        "Confirm that volume remains above its recent average before acting -- a move on quiet "
        "volume is weaker evidence than the same move with real participation behind it.",
        "Enter only after that confirmation, not before.",
        f"Immediately place the suggested stop-loss at {stop:.2f} ({result.stops.get('recommended', 'computed')} method).",
    ]

    if result.position and not result.position.get("error"):
        steps.append(
            f"Risk no more than the configured percentage of your capital -- "
            f"{result.position['risk_pct']:.2%} in this plan ({result.position['risk_amount']:.2f})."
        )
    else:
        steps.append("Risk no more than the configured percentage of your capital per trade.")

    if targets:
        steps.append(f"Take partial profit at Target 1 ({targets[0]['price']:.2f}).")

    if result.management:
        steps.append(
            f"Move the stop-loss to breakeven ({result.management['breakeven_trigger']:.2f}) if "
            "price reaches it, per your predefined management rules."
        )
    else:
        steps.append("Move the stop-loss to breakeven if your predefined management rules are met.")

    invalidation = result.invalidation_list[0] if result.invalidation_list else "the setup becomes invalid"
    steps.append(f"Exit completely if {invalidation[0].lower()}{invalidation[1:]}")

    return steps


def learn_section(result: AnalysisResult) -> list[dict]:
    """[{'question', 'answer'}, ...] -- a handful of Q&A cards mixing
    reused core-glossary terms with scanner-specific ones, only including
    a card when the underlying concept actually applies to this result."""
    if result.error or result.confluence is None:
        return []

    cards = [
        {"question": "What does the confidence score mean?", "answer": glossary_entry("confidence_score")},
        {"question": "What is VWAP, and why does it matter here?", "answer": glossary_entry("vwap")},
        {"question": "Why do support and resistance matter?", "answer": glossary_entry("support_resistance")},
        {"question": "Why should I avoid chasing the price?", "answer": glossary_entry("chasing_price")},
    ]

    if result.stops and result.stops.get("note"):
        cards.append({"question": "Why was this stop-loss chosen?", "answer": result.stops["note"]})

    tags_hint = (result.narrative or {}).get("summary", "") if result.narrative else ""
    if "breakout" in tags_hint.lower() or any(
        h.get("event") == "BOS" for h in (result.structure or {}).get("events", [])
    ):
        cards.append({"question": "What is a breakout?", "answer": glossary_entry("breakout")})

    return [c for c in cards if c["answer"]]
