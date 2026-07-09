"""
analytics/calendar.py

Daily aggregates for the calendar / heatmap views: per trading day, how
many trades closed and the net R. Dates come from outcome timestamps (the
day the result was realized, which is what a daily P&L view means).
"""

from collections import defaultdict

from analytics.metrics import closed_trades


def daily_calendar(trades: list[dict]) -> list[dict]:
    """[{"date": "YYYY-MM-DD", "trades", "wins", "losses", "net_r"}],
    chronological."""
    by_day: dict[str, dict] = defaultdict(lambda: {"trades": 0, "wins": 0, "losses": 0, "net_r": 0.0})
    for t in closed_trades(trades):
        day = (t["outcome_timestamp"] or t["timestamp"])[:10]
        bucket = by_day[day]
        bucket["trades"] += 1
        bucket["net_r"] += t["r_multiple"]
        if t["r_multiple"] > 0:
            bucket["wins"] += 1
        else:
            bucket["losses"] += 1

    return [{"date": day, **vals} for day, vals in sorted(by_day.items())]
