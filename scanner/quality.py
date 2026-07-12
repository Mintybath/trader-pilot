"""
scanner/quality.py

Turns a scan result's already-collected evidence into an explicit, gated
star rating (Ignore/Weak/Good/Excellent/Elite) rather than a bare score.
"Elite" specifically requires trend, volume, AND today's market regime to
all agree with the verdict, an acceptable risk-reward, no opposing level
sitting too close to entry, and no single strong counter-argument -- not
just a high score. When a result scores high enough for Elite but one
condition fails, it's downgraded to Excellent with the exact failed
condition named: the same "never fabricate, always explain" rule this
project applies everywhere else, now applied to WHY a setup didn't earn
the top rating.

Pure functions only -- no I/O, no new computation. Every check reads a
value analysis/confluence.py or analysis/trade_plan.py already computed.
"""

from dataclasses import dataclass, field

from analysis.confluence import BEAR, BULL, Confluence
from analysis.engine import AnalysisResult
from config import (
    ELITE_LEVEL_BUFFER_ATR,
    ELITE_MAX_COUNTER_WEIGHT,
    ELITE_MIN_RISK_REWARD,
    SCANNER_SCORE_NEUTRAL,
    SCANNER_SCORE_STRONG,
    SCANNER_SCORE_VERY_STRONG,
    SCANNER_SCORE_WATCHLIST_CANDIDATE,
)

STAR_LABELS = {5: "Elite", 4: "Excellent", 3: "Good", 2: "Weak", 1: "Ignore"}

_WHY_NOT_ELITE = {
    "trend_agrees": "The trend-family evidence leans against this verdict's direction.",
    "volume_agrees": "The volume-family evidence leans against this verdict's direction.",
    "regime_agrees": "Today's broader market regime leans against this verdict's direction.",
    "risk_reward_acceptable": f"The first target's risk-reward is below the {ELITE_MIN_RISK_REWARD:g}:1 bar Elite setups require.",
    "no_nearby_opposing_level": "A support/resistance level sits too close to entry, against this trade's direction.",
    "no_major_warning_signal": "At least one piece of evidence disagrees strongly enough to count as a major warning signal.",
}


@dataclass
class StarRating:
    stars: int
    label: str
    elite_gate: dict = field(default_factory=dict)  # only populated once score reaches the Elite band
    why_not_elite: str | None = None


def _family_agrees(family_scores: dict, family: str, verdict: str) -> bool:
    """True unless this family's evidence CLEARLY leans against the
    verdict's direction. A family with no evidence at all (e.g.
    market_context on a Range Bound day) has nothing to disagree with, so
    it counts as agreeing, not failing."""
    fam = family_scores.get(family, {})
    bull, bear = fam.get("bull", 0.0), fam.get("bear", 0.0)
    return bull >= bear if verdict == "BUY" else bear >= bull


def _strongest_counter_weight(confluence: Confluence, verdict: str) -> float:
    opposing = BEAR if verdict == "BUY" else BULL
    weights = [e.weight for e in confluence.evidence if e.direction == opposing]
    return max(weights) if weights else 0.0


def _opposing_level_too_close(result: AnalysisResult, verdict: str) -> bool:
    levels = result.snapshot.levels if result.snapshot else None
    atr = (result.stops or {}).get("atr")
    entry = result.snapshot.current_price if result.snapshot else None
    if not levels or atr is None or entry is None:
        return False  # nothing to check against -- not itself a reason to deny Elite

    buffer = ELITE_LEVEL_BUFFER_ATR * atr
    if verdict == "BUY":
        resistance = levels.get("resistance") or []
        return bool(resistance) and (resistance[0] - entry) < buffer
    support = levels.get("support") or []
    return bool(support) and (entry - support[0]) < buffer


def _stars_for_score(score: int) -> int:
    if score >= SCANNER_SCORE_VERY_STRONG:
        return 5
    if score >= SCANNER_SCORE_STRONG:
        return 4
    if score >= SCANNER_SCORE_WATCHLIST_CANDIDATE:
        return 3
    if score >= SCANNER_SCORE_NEUTRAL:
        return 2
    return 1


def star_rating(result: AnalysisResult, score: int) -> StarRating:
    """`score` is scanner.scoring.opportunity_score(result.confluence),
    passed in rather than recomputed so this and its caller's ScanResult
    never disagree on the underlying number."""
    base_stars = _stars_for_score(score)
    if base_stars < 5:
        return StarRating(stars=base_stars, label=STAR_LABELS[base_stars])

    conf = result.confluence
    if conf is None or conf.verdict not in ("BUY", "SELL"):
        # Structurally shouldn't happen -- scanner/scoring.py caps WAIT well
        # under this score band and NO_TRADE always scores 0 -- but "Elite"
        # is never a default label; without a real verdict to gate against,
        # cap at Excellent rather than assume the top rating.
        return StarRating(stars=4, label="Excellent")

    verdict = conf.verdict
    gate = {
        "trend_agrees": _family_agrees(conf.family_scores, "trend", verdict),
        "volume_agrees": _family_agrees(conf.family_scores, "volume", verdict),
        "regime_agrees": _family_agrees(conf.family_scores, "market_context", verdict),
        "risk_reward_acceptable": bool(result.targets) and result.targets[0]["rr"] >= ELITE_MIN_RISK_REWARD,
        "no_nearby_opposing_level": not _opposing_level_too_close(result, verdict),
        "no_major_warning_signal": _strongest_counter_weight(conf, verdict) < ELITE_MAX_COUNTER_WEIGHT,
    }

    if all(gate.values()):
        return StarRating(stars=5, label="Elite", elite_gate=gate)

    failed = next(name for name, passed in gate.items() if not passed)
    return StarRating(stars=4, label="Excellent", elite_gate=gate, why_not_elite=_WHY_NOT_ELITE[failed])


def compare_to_next(result, next_result) -> str | None:
    """A single comparative sentence: which evidence families favor
    `result` most over `next_result` -- two adjacent, already-scored
    scanner.engine.ScanResult objects from the SAME sorted scan (so the
    comparison is always apples-to-apples: same mode, same universe, same
    candle window). Purely descriptive -- reuses each result's already-
    collected family_scores, no new computation, and never claims one WILL
    outperform the other, only that more evidence currently agrees.
    Returns None when either result errored or `result` isn't a real
    BUY/SELL verdict (nothing to compare a WAIT/NO_TRADE's "strength" on)."""
    if result.error or next_result.error or result.verdict not in ("BUY", "SELL"):
        return None

    side = "bull" if result.verdict == "BUY" else "bear"
    a, b = result.family_scores or {}, next_result.family_scores or {}

    deltas = {family: a.get(family, {}).get(side, 0.0) - b.get(family, {}).get(side, 0.0) for family in a}
    favoring = {f: d for f, d in deltas.items() if d > 0}
    if not favoring:
        return (
            f"Scored higher than {next_result.ticker} mainly on overall evidence agreement "
            f"({result.confidence}% vs {next_result.confidence}%)."
        )

    top = sorted(favoring, key=lambda f: favoring[f], reverse=True)[:2]
    names = " and ".join(f.replace("_", " ") for f in top)
    return f"Scored higher than {next_result.ticker} on {names}."
