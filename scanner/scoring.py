"""
scanner/scoring.py

Turns an analysis/confluence.Confluence result into an opportunity score
(0-100) and a plain-English label. This is deliberately NOT the same
number as Confluence.confidence: confidence measures "how much evidence
agrees with the CURRENT verdict" -- for a WAIT or NO_TRADE verdict, that
can be a high number while representing zero trading opportunity (strong
evidence that nothing is happening is not a strong setup). The scanner
needs a score that only rewards evidence quality behind an ACTIONABLE
verdict.

Score = evidence agreement, never "probability of profit" -- same rule the
rest of this project holds to everywhere confidence is shown.
"""

from analysis.confluence import Confluence
from config import (
    SCANNER_SCORE_NEUTRAL,
    SCANNER_SCORE_STRONG,
    SCANNER_SCORE_VERY_STRONG,
    SCANNER_SCORE_WATCHLIST_CANDIDATE,
)

# WAIT means "no trigger yet" -- real, but not an opportunity to act on
# today. Its score is derived from confidence but capped well under the
# Neutral band, so a WAIT can never outrank a genuine BUY/SELL. NO_TRADE
# means the market itself is untradeable right now -- always 0, "Avoid".
WAIT_SCORE_CAP = SCANNER_SCORE_NEUTRAL - 5


def opportunity_score(confluence: Confluence) -> int:
    if confluence.verdict in ("BUY", "SELL"):
        return int(round(confluence.confidence))
    if confluence.verdict == "WAIT":
        return int(round(min(WAIT_SCORE_CAP, confluence.confidence * 0.5)))
    return 0  # NO_TRADE


def label_for_score(score: int) -> str:
    """Bands chosen so the spec's five example scores (92/84/73/58/<50)
    each land in their intended label exactly."""
    if score >= SCANNER_SCORE_VERY_STRONG:
        return "Very Strong Setup"
    if score >= SCANNER_SCORE_STRONG:
        return "Strong Setup"
    if score >= SCANNER_SCORE_WATCHLIST_CANDIDATE:
        return "Watchlist Candidate"
    if score >= SCANNER_SCORE_NEUTRAL:
        return "Neutral"
    return "Avoid"
