"""
analytics/equity.py

The R-based equity curve: cumulative sum of realized R over closed trades
in outcome order. Plotted in R, not currency -- the journal has no share
counts, and converting R to rupees with an assumed size would be inventing
a P&L that never happened.
"""

from analytics.metrics import closed_trades


def equity_curve(trades: list[dict]) -> list[dict]:
    """[{"timestamp", "ticker", "r": trade R, "cum_r": running total}]"""
    cum = 0.0
    points = []
    for t in closed_trades(trades):
        cum += t["r_multiple"]
        points.append(
            {
                "timestamp": t["outcome_timestamp"] or t["timestamp"],
                "ticker": t["ticker"],
                "r": t["r_multiple"],
                "cum_r": cum,
            }
        )
    return points


def r_distribution(trades: list[dict], bin_width: float = 0.5) -> list[dict]:
    """Histogram of realized R: [{"bin_low", "bin_high", "count"}]. Bins are
    aligned to zero so wins and losses never share a bin."""
    rs = [t["r_multiple"] for t in closed_trades(trades)]
    if not rs:
        return []

    import math

    lo = math.floor(min(rs) / bin_width) * bin_width
    hi = math.ceil(max(rs) / bin_width) * bin_width
    edges = []
    edge = lo
    while edge < hi:
        edges.append(edge)
        edge = round(edge + bin_width, 10)

    bins = []
    for e in edges:
        count = sum(1 for r in rs if e <= r < e + bin_width) + (
            sum(1 for r in rs if r == hi) if e + bin_width >= hi else 0
        )
        bins.append({"bin_low": e, "bin_high": round(e + bin_width, 10), "count": count})
    return bins
