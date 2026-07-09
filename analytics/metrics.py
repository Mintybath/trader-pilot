"""
analytics/metrics.py

Headline performance metrics over closed journal trades. Input is the list
of trade dicts from journal.store.get_all_trades, each augmented with
"r_multiple" via pipeline.compute_r_multiple (the API layer does that join;
these functions are pure).

Honesty rules baked in:
  * Sharpe is only reported with >= SHARPE_MIN_TRADES closed trades, and is
    the PER-TRADE ratio (mean R / std R), not annualized -- annualizing a
    handful of paper trades would be numerology.
  * Every metric returns None rather than a fake 0 when undefined.
"""

import math

SHARPE_MIN_TRADES = 20


def closed_trades(trades: list[dict]) -> list[dict]:
    """Closed trades with a usable R, oldest first (journal returns newest
    first)."""
    usable = [t for t in trades if t["status"] != "OPEN" and t.get("r_multiple") is not None]
    return sorted(usable, key=lambda t: t["outcome_timestamp"] or t["timestamp"])


def summary(trades: list[dict]) -> dict:
    """
    {"total", "open", "closed", "wins", "losses", "win_rate", "net_r",
     "avg_r", "avg_win_r", "avg_loss_r", "profit_factor", "expectancy_r",
     "sharpe_per_trade", "max_drawdown_r", "best_r", "worst_r",
     "max_win_streak", "max_loss_streak", "current_streak"}
    """
    closed = closed_trades(trades)
    rs = [t["r_multiple"] for t in closed]
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]

    n = len(rs)
    gross_win = sum(wins)
    gross_loss = -sum(losses)

    sharpe = None
    if n >= SHARPE_MIN_TRADES:
        mean = sum(rs) / n
        var = sum((r - mean) ** 2 for r in rs) / (n - 1)
        std = math.sqrt(var)
        sharpe = round(mean / std, 2) if std > 0 else None

    return {
        "total": len(trades),
        "open": sum(1 for t in trades if t["status"] == "OPEN"),
        "closed": n,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": len(wins) / n if n else None,
        "net_r": sum(rs) if n else None,
        "avg_r": sum(rs) / n if n else None,
        "avg_win_r": sum(wins) / len(wins) if wins else None,
        "avg_loss_r": sum(losses) / len(losses) if losses else None,
        "profit_factor": (gross_win / gross_loss) if gross_loss > 0 else None,
        "expectancy_r": sum(rs) / n if n else None,
        "sharpe_per_trade": sharpe,
        "sharpe_note": (
            f"Per-trade Sharpe (mean R / std R), only shown with >= {SHARPE_MIN_TRADES} closed trades -- "
            "not annualized, deliberately."
        ),
        "max_drawdown_r": max_drawdown_r(rs),
        "best_r": max(rs) if rs else None,
        "worst_r": min(rs) if rs else None,
        **streaks(rs),
    }


def max_drawdown_r(rs: list[float]) -> float | None:
    """Largest peak-to-trough fall of the cumulative-R curve."""
    if not rs:
        return None
    peak = cum = 0.0
    worst = 0.0
    for r in rs:
        cum += r
        peak = max(peak, cum)
        worst = min(worst, cum - peak)
    return worst


def streaks(rs: list[float]) -> dict:
    max_win = max_loss = cur = 0
    for r in rs:
        if r > 0:
            cur = cur + 1 if cur > 0 else 1
            max_win = max(max_win, cur)
        else:
            cur = cur - 1 if cur < 0 else -1
            max_loss = max(max_loss, -cur)
    return {"max_win_streak": max_win, "max_loss_streak": max_loss, "current_streak": cur}
