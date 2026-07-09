"""
analysis/narrative.py

Deterministic narrative rendering. Takes the Confluence result (whose
Evidence sentences were built WITH their numbers at collection time) and
assembles the reasons / counter-arguments / summary sections. This module
adds no vocabulary of its own beyond connective phrasing -- it cannot
fabricate a reason because it has no way to construct one: it only sorts,
selects, and joins sentences that already carry their data.

The original signals/explain.py explanation (glossary-backed, produced by
the unchanged pipeline) is presented alongside, verbatim -- this narrative
extends it, it does not replace it.
"""

from analysis.confluence import BEAR, BULL, Confluence

VERDICT_LABELS = {
    "BUY": "BUY signal",
    "SELL": "SELL signal",
    "WAIT": "WAIT -- no trigger",
    "NO_TRADE": "NO TRADE -- conditions unsuitable",
}


def build_narrative(conf: Confluence) -> dict:
    """
    {"headline", "summary", "reasons": [...], "counter_arguments": [...],
     "neutral_observations": [...]} -- all strings straight from Evidence.
    """
    if conf.verdict == "BUY":
        aligned_dir, against_dir = BULL, BEAR
    elif conf.verdict == "SELL":
        aligned_dir, against_dir = BEAR, BULL
    else:
        # For WAIT / NO_TRADE, "reasons" is whichever side has more weight
        # (why the market leans that way), counters are the other side.
        aligned_dir = BULL if conf.bull_score >= conf.bear_score else BEAR
        against_dir = BEAR if aligned_dir == BULL else BULL

    by_weight = sorted(conf.evidence, key=lambda e: e.weight, reverse=True)
    reasons = [e.sentence for e in by_weight if e.direction == aligned_dir]
    counters = [e.sentence for e in by_weight if e.direction == against_dir]
    neutral = [e.sentence for e in by_weight if e.direction not in (aligned_dir, against_dir)]

    headline = (
        f"{VERDICT_LABELS[conf.verdict]} · confidence {conf.confidence}% ({conf.confidence_band}) -- "
        f"evidence agreement, not probability of profit."
    )

    if conf.verdict in ("BUY", "SELL"):
        lead = f"{conf.verdict} because:"
    elif conf.verdict == "NO_TRADE":
        lead = conf.no_trade_reason or "No trade: the market offers nothing to work with."
    else:
        side = "bullish" if aligned_dir == BULL else "bearish"
        lead = f"No entry trigger has fired. The weight of evidence currently leans {side}:"

    top = reasons[:5]
    summary = lead if conf.verdict == "NO_TRADE" else lead + "\n" + "\n".join(f"  - {s}" for s in top)

    return {
        "headline": headline,
        "summary": summary,
        "reasons": reasons,
        "counter_arguments": counters,
        "neutral_observations": neutral,
    }
