"""
analytics/breakdown.py

Performance sliced by ticker, by rule condition, by signal direction, and
-- via the user's trade notes -- by mistake tag. The mistake analysis is
the journal feature that actually changes behavior: "trades tagged
'chased_entry' average -0.8R" is feedback a trader can act on.
"""

from collections import defaultdict

from analytics.metrics import closed_trades


def _bucket_stats(rs: list[float]) -> dict:
    wins = [r for r in rs if r > 0]
    return {
        "trades": len(rs),
        "wins": len(wins),
        "win_rate": len(wins) / len(rs) if rs else None,
        "net_r": sum(rs),
        "avg_r": sum(rs) / len(rs) if rs else None,
    }


def _grouped(closed: list[dict], key_fn) -> list[dict]:
    groups: dict[str, list[float]] = defaultdict(list)
    for t in closed:
        for key in key_fn(t):
            groups[key].append(t["r_multiple"])
    return [{"key": k, **_bucket_stats(rs)} for k, rs in sorted(groups.items(), key=lambda kv: sum(kv[1]))]


def by_ticker(trades: list[dict]) -> list[dict]:
    return _grouped(closed_trades(trades), lambda t: [t["ticker"]])


def by_signal_type(trades: list[dict]) -> list[dict]:
    return _grouped(closed_trades(trades), lambda t: [t["signal_type"]])


def by_rule_condition(trades: list[dict]) -> list[dict]:
    """rule_fired is a comma-separated condition list -- a trade counts
    toward every condition that was part of its trigger."""
    return _grouped(closed_trades(trades), lambda t: [c for c in (t.get("rule_fired") or "").split(",") if c])


def by_mistake_tag(trades: list[dict], notes: list[dict]) -> list[dict]:
    """Slice R by the mistake tags the user attached. `notes` are
    userdata.store.get_trade_notes rows (mistake_tags already list-ified)."""
    tags_by_trade: dict[int, set] = defaultdict(set)
    for note in notes:
        tags_by_trade[note["trade_id"]].update(note["mistake_tags"])

    closed = closed_trades(trades)
    tagged = _grouped(
        [t for t in closed if tags_by_trade.get(t["id"])],
        lambda t: sorted(tags_by_trade[t["id"]]),
    )
    clean = [t for t in closed if not tags_by_trade.get(t["id"])]
    if clean:
        tagged.append({"key": "(no mistakes tagged)", **_bucket_stats([t["r_multiple"] for t in clean])})
    return tagged
