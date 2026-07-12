"""
analytics/coach.py

The Personal Coach: real auto-detection where the data genuinely supports
it, honest reliance on the user's own manually-entered mistake tags
everywhere else. Sibling to analytics/breakdown.py, reusing its
by_mistake_tag() output as a base rather than recomputing anything it
already provides.

Only one pattern here is auto-detected without any user input:
counter-trend entries (comparing a trade's signal direction against its
trend_at_entry column -- journal/store.py, only present for trades logged
after the Live Trade Assistant shipped). Everything else (chased_entry,
oversized, moved_stop_wider, ...) has no reliable signal anywhere in the
stored data to infer it from, so the Coach reports on those exactly as
the user tagged them -- never a fabricated inference.
"""

from analytics.breakdown import by_mistake_tag
from analytics.metrics import closed_trades

_RECENCY_WINDOW = 10


def counter_trend_rate(trades: list[dict]) -> dict:
    """
    {"eligible_trades", "counter_trend_trades", "counter_trend_net_r",
     "with_trend_net_r", "note"}

    "Eligible" = closed trades with a recorded trend_at_entry (older
    trades, logged before that column existed, are honestly excluded --
    never backfilled with a guess). Counter-trend = a BUY logged with
    trend_at_entry "downtrend", or a SELL logged with "uptrend"; a
    non-directional entry context ("range"/"insufficient_data") is
    neither counter-trend nor with-trend -- there was no trend to go
    against or with.
    """
    closed = closed_trades(trades)
    eligible = [t for t in closed if t.get("trend_at_entry") is not None]

    if not eligible:
        return {
            "eligible_trades": 0,
            "counter_trend_trades": 0,
            "counter_trend_net_r": None,
            "with_trend_net_r": None,
            "note": (
                "No closed trades yet carry entry-trend data (tracked only for trades logged after the "
                "Live Trade Assistant shipped) -- nothing to analyze yet."
            ),
        }

    def unfavorable_trend(t: dict) -> str:
        return "downtrend" if t["signal_type"] == "BUY" else "uptrend"

    def favorable_trend(t: dict) -> str:
        return "uptrend" if t["signal_type"] == "BUY" else "downtrend"

    counter = [t for t in eligible if t["trend_at_entry"] == unfavorable_trend(t)]
    with_trend = [t for t in eligible if t["trend_at_entry"] == favorable_trend(t)]

    counter_net_r = sum(t["r_multiple"] for t in counter)
    with_trend_net_r = sum(t["r_multiple"] for t in with_trend)

    if counter:
        note = (
            f"{len(counter)} of your last {len(eligible)} trades with recorded entry-trend data were entered "
            f"against the prevailing trend, for a combined net {counter_net_r:+.2f}R"
            + (f" (vs. {with_trend_net_r:+.2f}R from {len(with_trend)} with-trend trades)." if with_trend else ".")
        )
    else:
        note = f"None of your last {len(eligible)} trades with recorded entry-trend data were entered against the prevailing trend."

    return {
        "eligible_trades": len(eligible),
        "counter_trend_trades": len(counter),
        "counter_trend_net_r": counter_net_r,
        "with_trend_net_r": with_trend_net_r,
        "note": note,
    }


def mistake_trend(trades: list[dict], notes: list[dict]) -> list[dict]:
    """
    For each mistake tag the user has ever applied, splits its tagged
    trades into the most-recent _RECENCY_WINDOW vs. the _RECENCY_WINDOW
    before that (chronological -- closed_trades' own oldest-first order)
    to surface whether a self-tagged habit is improving or worsening,
    not just how costly it's been overall (that's by_mistake_tag()'s job).

    [{"tag", "total_trades", "recent_avg_r", "prior_avg_r", "trend"}, ...]
    `trend` is "improving" | "worsening" | "steady" | None (not enough
    history in one or both windows to compare).
    """
    tags_by_trade: dict[int, set] = {}
    for note in notes:
        tags_by_trade.setdefault(note["trade_id"], set()).update(note["mistake_tags"])

    closed = closed_trades(trades)
    by_tag: dict[str, list[dict]] = {}
    for t in closed:
        for tag in tags_by_trade.get(t["id"], ()):
            by_tag.setdefault(tag, []).append(t)

    out = []
    for tag, tagged in sorted(by_tag.items()):
        recent = tagged[-_RECENCY_WINDOW:]
        prior = tagged[-2 * _RECENCY_WINDOW : -_RECENCY_WINDOW]
        recent_avg = sum(t["r_multiple"] for t in recent) / len(recent) if recent else None
        prior_avg = sum(t["r_multiple"] for t in prior) / len(prior) if prior else None

        trend = None
        if recent_avg is not None and prior_avg is not None:
            trend = "improving" if recent_avg > prior_avg else "worsening" if recent_avg < prior_avg else "steady"

        out.append(
            {
                "tag": tag,
                "total_trades": len(tagged),
                "recent_avg_r": recent_avg,
                "prior_avg_r": prior_avg,
                "trend": trend,
            }
        )
    return out


def top_coaching_insight(trades: list[dict], notes: list[dict]) -> dict | None:
    """
    The single highest-net-R-impact pattern (the auto-detected
    counter-trend rate, or a user-tagged mistake) -- one clear, ranked
    takeaway rather than a wall of stats, matching "show actionable
    coaching" rather than a data dump. None if nothing found is actually
    costing R yet (there's nothing to headline).
    """
    candidates = []

    ct = counter_trend_rate(trades)
    if ct["counter_trend_trades"] > 0:
        candidates.append(
            {
                "pattern": "Counter-trend entries",
                "net_r_impact": ct["counter_trend_net_r"],
                "trade_count": ct["counter_trend_trades"],
                "note": ct["note"],
            }
        )

    for bucket in by_mistake_tag(trades, notes):
        if bucket["key"] == "(no mistakes tagged)":
            continue
        candidates.append(
            {
                "pattern": bucket["key"],
                "net_r_impact": bucket["net_r"],
                "trade_count": bucket["trades"],
                "note": (
                    f"Trades tagged '{bucket['key']}' average {bucket['avg_r']:+.2f}R over {bucket['trades']} "
                    f"trade(s), net {bucket['net_r']:+.2f}R."
                ),
            }
        )

    if not candidates:
        return None

    worst = min(candidates, key=lambda c: c["net_r_impact"])
    if worst["net_r_impact"] >= 0:
        return None  # nothing found is costing you R yet -- no headline needed

    return worst
