"""
scanner/filters.py

Strategy filters are just tag membership checks -- every filter name in
STRATEGY_FILTERS corresponds exactly to a tag scanner/tags.derive_tags()
can produce, so "combine filters" is plain set intersection (AND
semantics), matching the spec's example ("Intraday * High Volume *
Breakout" = all three must hold at once). Mode (Intraday/Swing/Long Term)
is not a filter here -- it selects which scan function runs, handled by
scanner/engine.py.
"""

STRATEGY_FILTERS = (
    "Momentum",
    "Breakout",
    "Reversal",
    "Pullback",
    "Trend Following",
    "Mean Reversion",
    "Low Risk",
    "High Volume",
    "Large Cap",
    "Mid Cap",
    "Small Cap",
    "ETF",
    "Index",
    "Crypto",
)

_VALID_FILTERS = set(STRATEGY_FILTERS)


def validate_filters(filters: list[str]) -> set[str]:
    """Raises ValueError naming any filter that isn't real -- the same
    fail-loudly-and-specifically convention data/fetch.py's period-limit
    guard uses, rather than silently ignoring an unrecognized filter."""
    requested = set(filters)
    unknown = requested - _VALID_FILTERS
    if unknown:
        raise ValueError(f"unknown filter(s): {sorted(unknown)} -- available: {list(STRATEGY_FILTERS)}")
    return requested


def matches(tags: set[str], selected_filters: set[str]) -> bool:
    """True if every selected filter is present in `tags` -- AND
    semantics. No filters selected always matches (an empty filter set
    means 'show everything')."""
    return selected_filters.issubset(tags)
