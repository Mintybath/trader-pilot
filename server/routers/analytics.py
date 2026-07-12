"""server/routers/analytics.py -- journal performance analytics. Pure reads:
join journal rows with compute_r_multiple, hand to analytics/*."""

import sqlite3

from fastapi import APIRouter, Depends

from analytics.breakdown import by_mistake_tag, by_rule_condition, by_signal_type, by_ticker
from analytics.calendar import daily_calendar
from analytics.coach import counter_trend_rate, mistake_trend, top_coaching_insight
from analytics.equity import equity_curve, r_distribution
from analytics.metrics import summary
from journal.store import get_all_trades
from pipeline import compute_r_multiple
from server.deps import get_db
from userdata.store import get_trade_notes

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


def _trades_with_r(conn) -> list[dict]:
    return [{**t, "r_multiple": compute_r_multiple(t)} for t in get_all_trades(conn)]


@router.get("/summary")
def analytics_summary(conn: sqlite3.Connection = Depends(get_db)):
    return summary(_trades_with_r(conn))


@router.get("/equity")
def analytics_equity(conn: sqlite3.Connection = Depends(get_db)):
    return {"curve": equity_curve(_trades_with_r(conn))}


@router.get("/calendar")
def analytics_calendar(conn: sqlite3.Connection = Depends(get_db)):
    return {"days": daily_calendar(_trades_with_r(conn))}


@router.get("/distribution")
def analytics_distribution(conn: sqlite3.Connection = Depends(get_db)):
    return {"bins": r_distribution(_trades_with_r(conn))}


@router.get("/breakdown")
def analytics_breakdown(conn: sqlite3.Connection = Depends(get_db)):
    trades = _trades_with_r(conn)
    return {
        "by_ticker": by_ticker(trades),
        "by_signal_type": by_signal_type(trades),
        "by_rule_condition": by_rule_condition(trades),
        "by_mistake_tag": by_mistake_tag(trades, get_trade_notes(conn)),
    }


@router.get("/coach")
def analytics_coach(conn: sqlite3.Connection = Depends(get_db)):
    trades = _trades_with_r(conn)
    notes = get_trade_notes(conn)
    return {
        "counter_trend": counter_trend_rate(trades),
        "mistake_trend": mistake_trend(trades, notes),
        "top_insight": top_coaching_insight(trades, notes),
    }
