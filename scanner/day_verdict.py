"""
scanner/day_verdict.py

The NO TRADE Day-Level Engine: a single, market-wide "Today's
Recommendation" -- TRADE or NO_TRADE -- for the whole session, distinct
from any one ticker's own per-candle NO_TRADE verdict (analysis/confluence.py).
"If the evidence isn't strong enough, recommend NO TRADE": when nothing in
the scanned universe clears the Excellent/Elite star bar (scanner/quality.py),
standing aside for the day is the disciplined, explicitly-stated choice --
never silently hidden, never forced into recommending something anyway.

Pure aggregation over already-computed ScanResult/RegimeResult data -- no
new fetch, no new scoring logic.
"""

from dataclasses import dataclass

from regime.classifier import RegimeResult

_MIN_STARS_FOR_TRADE_DAY = 4  # Excellent or Elite -- see scanner/quality.py's STAR_LABELS


@dataclass
class DayRecommendation:
    verdict: str  # "TRADE" | "NO_TRADE"
    reason: str
    best_ticker: str | None = None
    best_stars: int | None = None
    best_label: str | None = None


def _regime_note(regime: RegimeResult | None) -> str:
    if regime is None or regime.error:
        return ""
    return f" Today's regime: {regime.direction_label}, {regime.volatility_label} volatility, {regime.day_type_label}."


def day_recommendation(scan_results: list, regime: RegimeResult | None = None) -> DayRecommendation:
    """
    `scan_results` is typically the combination of a fresh intraday AND
    swing scan across the Scanner Universe (the caller decides what to
    combine -- this function only aggregates whatever list it's given).

    TRADE when at least one result reaches the Excellent/Elite star band;
    otherwise NO_TRADE, naming the single best-available result found and
    (when available) today's broader regime as supporting context -- the
    regime is never the sole reason to stand aside, only color for why.
    """
    clean = [r for r in scan_results if not r.error]
    if not clean:
        return DayRecommendation(
            verdict="NO_TRADE",
            reason="No usable scan results came back today -- data couldn't be fetched across the universe. "
            "There's nothing to recommend until that's resolved.",
        )

    best = max(clean, key=lambda r: r.stars)

    if best.stars >= _MIN_STARS_FOR_TRADE_DAY:
        return DayRecommendation(
            verdict="TRADE",
            reason=(
                f"{best.ticker} reaches {best.stars} stars ({best.star_label}) -- today's evidence supports "
                f"at least one high-quality setup.{_regime_note(regime)}"
            ),
            best_ticker=best.ticker,
            best_stars=best.stars,
            best_label=best.star_label,
        )

    return DayRecommendation(
        verdict="NO_TRADE",
        reason=(
            f"No scanned result reached Excellent or better today (best: {best.ticker} at {best.stars} "
            f"star(s), '{best.star_label}').{_regime_note(regime)} Standing aside is the disciplined choice "
            "when the evidence isn't strong enough -- not every day has to produce a trade."
        ),
        best_ticker=best.ticker,
        best_stars=best.stars,
        best_label=best.star_label,
    )
