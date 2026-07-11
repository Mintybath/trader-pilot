"""
regime/classifier.py

RegimeResult + pure classification functions -- no network, no I/O.
Mirrors analysis/confluence.py's shape: every reasoning sentence is built
WITH its numbers at classification time, the same "a sentence physically
cannot exist without its value" guarantee the confluence engine enforces.

Three ORTHOGONAL fields, not one forced label -- a day can honestly be
"Strong Bull Trend" AND "Trend Day" AND "Low Volatility" simultaneously.
Collapsing direction/day-shape/volatility into a single mutually-exclusive
enum would be less honest than treating them as the independent axes they
actually are.
"""

from dataclasses import dataclass, field

from config import (
    ADX_CHOP_THRESHOLD,
    REGIME_ADX_STRONG_THRESHOLD,
    REGIME_OPENING_STRENGTH_THRESHOLD,
    VIX_ELEVATED_MAX,
    VIX_LOW_MAX,
)

# Direction label -> (suggested strategy tags, caution tags), reusing
# scanner/filters.py's exact STRATEGY_FILTERS vocabulary rather than
# inventing a parallel one.
_DIRECTION_SUGGESTIONS = {
    "Strong Bull Trend": (["Trend Following", "Momentum", "Breakout"], []),
    "Weak Bull Trend": (["Trend Following", "Pullback"], ["Breakout"]),
    "Strong Bear Trend": (["Trend Following", "Momentum", "Breakout"], []),
    "Weak Bear Trend": (["Trend Following", "Pullback"], ["Breakout"]),
    "Range Bound": (["Mean Reversion", "Pullback"], ["Breakout", "Momentum"]),
}


@dataclass
class RegimeResult:
    direction_label: str = "Range Bound"
    volatility_label: str = "Normal"
    day_type_label: str = "Undetermined"
    direction_reasons: list[str] = field(default_factory=list)
    volatility_reasons: list[str] = field(default_factory=list)
    day_type_reasons: list[str] = field(default_factory=list)
    suggested_strategies: list[str] = field(default_factory=list)
    caution_strategies: list[str] = field(default_factory=list)
    universe_breadth: float | None = None  # % uptrend - % downtrend across the scanned universe, -100..100
    vix_value: float | None = None
    nifty_trend: str = "insufficient_data"
    banknifty_trend: str = "insufficient_data"
    adx_nifty: float | None = None
    error: str | None = None  # set only when core data (NIFTY/BANKNIFTY) couldn't be fetched at all


def classify_direction(nifty_trend: str, banknifty_trend: str, adx_value: float | None) -> tuple[str, list[str]]:
    """
    Strong/Weak Bull/Bear Trend when NIFTY and BANKNIFTY agree AND ADX
    confirms a real trend exists (strength split at REGIME_ADX_STRONG_THRESHOLD,
    "any trend at all" split at ADX_CHOP_THRESHOLD); Range Bound otherwise
    (no real trend, or the two indices disagree on direction).
    """
    reasons: list[str] = []
    if adx_value is None:
        reasons.append("NIFTY's ADX is unavailable (insufficient data) -- defaulting to Range Bound.")
        return "Range Bound", reasons

    trending = adx_value >= ADX_CHOP_THRESHOLD
    strong = adx_value >= REGIME_ADX_STRONG_THRESHOLD
    both_up = nifty_trend == "uptrend" and banknifty_trend == "uptrend"
    both_down = nifty_trend == "downtrend" and banknifty_trend == "downtrend"

    if not trending:
        reasons.append(
            f"NIFTY's ADX at {adx_value:.0f} is below the chop threshold ({ADX_CHOP_THRESHOLD}) -- no real trend to lean on today."
        )
        return "Range Bound", reasons

    if both_up:
        label = "Strong Bull Trend" if strong else "Weak Bull Trend"
        reasons.append(
            f"NIFTY and BANKNIFTY are both in confirmed uptrends, with NIFTY's ADX at {adx_value:.0f} "
            f"({'at or above' if strong else 'below'} the strong-trend threshold of {REGIME_ADX_STRONG_THRESHOLD})."
        )
        return label, reasons

    if both_down:
        label = "Strong Bear Trend" if strong else "Weak Bear Trend"
        reasons.append(
            f"NIFTY and BANKNIFTY are both in confirmed downtrends, with NIFTY's ADX at {adx_value:.0f} "
            f"({'at or above' if strong else 'below'} the strong-trend threshold of {REGIME_ADX_STRONG_THRESHOLD})."
        )
        return label, reasons

    reasons.append(
        f"NIFTY ({nifty_trend}) and BANKNIFTY ({banknifty_trend}) disagree on direction -- "
        "no unified market trend today, even with ADX confirming volatility exists."
    )
    return "Range Bound", reasons


def classify_volatility(vix_value: float | None, nifty_atr_pct: float | None) -> tuple[str, list[str]]:
    """High/Normal/Low from India VIX's level, with NIFTY's own ATR% shown
    for cross-reference only (never asserted as "confirming" the VIX read --
    that would be a fuzzier claim than the numbers alone support)."""
    reasons: list[str] = []
    if vix_value is None:
        reasons.append("India VIX data is unavailable -- defaulting to Normal volatility classification.")
        return "Normal", reasons

    if vix_value > VIX_ELEVATED_MAX:
        label = "High"
        reasons.append(f"India VIX at {vix_value:.1f} is above {VIX_ELEVATED_MAX:.0f} -- an elevated-fear reading.")
    elif vix_value <= VIX_LOW_MAX:
        label = "Low"
        reasons.append(f"India VIX at {vix_value:.1f} is at or below {VIX_LOW_MAX:.0f} -- a historically calm reading.")
    else:
        label = "Normal"
        reasons.append(f"India VIX at {vix_value:.1f} sits within its normal {VIX_LOW_MAX:.0f}-{VIX_ELEVATED_MAX:.0f} band.")

    if nifty_atr_pct is not None:
        reasons.append(f"For cross-reference, NIFTY's own ATR is currently {nifty_atr_pct:.2%} of price.")
    return label, reasons


def classify_day_type(opening_strength_pct: float | None, reversed_through_open: bool) -> tuple[str, list[str]]:
    """Trend Day (a strong opening move that held) vs. Mean Reversion Day (a
    strong opening move that reversed back through its own opening range)
    vs. Undetermined (the move so far is too small, or too little of the
    session has completed, to call either honestly)."""
    if opening_strength_pct is None:
        return "Undetermined", ["Not enough of today's session has completed yet to classify the day type."]

    magnitude = abs(opening_strength_pct)
    if magnitude < REGIME_OPENING_STRENGTH_THRESHOLD:
        return "Undetermined", [
            f"The opening move was only {magnitude:.2%} -- below the {REGIME_OPENING_STRENGTH_THRESHOLD:.1%} "
            "threshold this classifier requires before calling a day type."
        ]

    if reversed_through_open:
        return "Mean Reversion Day", [
            f"An initial {magnitude:.2%} opening move reversed back through its own opening range -- "
            "a mean-reversion-day signature."
        ]

    return "Trend Day", [
        f"The opening {magnitude:.2%} move has held without price reversing back through the opening range -- "
        "a trend-day signature."
    ]


def suggested_strategies(direction_label: str, volatility_label: str) -> tuple[list[str], list[str]]:
    """Regime -> a small, fixed mapping onto scanner/filters.py's existing
    strategy-tag vocabulary. Never a new tag namespace."""
    base_suggested, base_caution = _DIRECTION_SUGGESTIONS.get(direction_label, ([], []))
    suggested, caution = list(base_suggested), list(base_caution)

    if volatility_label == "High":
        if "Low Risk" not in suggested:
            suggested.append("Low Risk")
        if "Breakout" not in caution:
            caution.append("Breakout")

    return suggested, caution
