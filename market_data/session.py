"""
market_data/session.py

NSE trading-session math -- pure, deterministic, no network. This is the
one place "is the market open" and "when does the next candle close" live;
market_data/cache.py's CandleCache uses it to decide when a refetch is
actually worthwhile, and the frontend's lib/marketClock.js mirrors the same
rules for client-side refresh scheduling and the topbar status pill.

Scope limit, stated honestly: this knows NSE's regular Monday-Friday
09:15-15:30 IST session only. It has no exchange-holiday calendar (NSE
publishes a new one every year; treating a holiday as a trading day would
make the cache wait for a candle that will never arrive, which is the
safe-by-default failure mode -- a stale cache serves last-known data rather
than hammering Yahoo for a session that never opened). Documented as a
known limitation rather than silently assumed away.
"""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

MARKET_OPEN = time(9, 15)
MARKET_CLOSE = time(15, 30)

# Candle size (minutes) for every intraday interval this project's fetch
# layer supports. "1d" is handled separately (see next_candle_close).
_INTERVAL_MINUTES = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "60m": 60, "1h": 60}


def _to_ist(dt: datetime) -> datetime:
    """Naive datetimes are assumed to already be IST (matching
    data/fetch.py's own tz-aware-IST convention); aware datetimes are
    converted."""
    return dt.replace(tzinfo=IST) if dt.tzinfo is None else dt.astimezone(IST)


def is_trading_day(dt: datetime) -> bool:
    """Weekday only (Mon-Fri) -- see module docstring for the holiday-
    calendar limitation."""
    return _to_ist(dt).weekday() < 5


def is_market_open(dt: datetime | None = None) -> bool:
    """True during NSE's regular session on a trading day. Both session
    boundaries are inclusive -- a candle timestamped exactly at open or
    close is still "during" the session."""
    ist = _to_ist(dt or datetime.now(IST))
    return is_trading_day(ist) and MARKET_OPEN <= ist.time() <= MARKET_CLOSE


def _session_bounds(local_date: datetime) -> tuple[datetime, datetime]:
    open_dt = local_date.replace(hour=MARKET_OPEN.hour, minute=MARKET_OPEN.minute, second=0, microsecond=0)
    close_dt = local_date.replace(hour=MARKET_CLOSE.hour, minute=MARKET_CLOSE.minute, second=0, microsecond=0)
    return open_dt, close_dt


def _next_trading_session_open(dt: datetime) -> datetime:
    """The open time of the next session at or after `dt`: today's open if
    `dt` is before today's open on a trading day, otherwise the next
    trading day's open."""
    ist = _to_ist(dt)
    open_dt, _ = _session_bounds(ist)
    if ist <= open_dt and is_trading_day(ist):
        return open_dt
    candidate = ist + timedelta(days=1)
    while not is_trading_day(candidate):
        candidate += timedelta(days=1)
    return _session_bounds(candidate)[0]


def next_candle_close(interval: str, now: datetime | None = None) -> datetime:
    """
    When the next `interval` candle should have closed (and a fresh fetch
    could return it), from `now`. Always a real candle boundary -- aligned
    to the session open and stepped by the interval, clamped to session
    close (so an interval that doesn't evenly divide the 375-minute session,
    e.g. 60m, correctly reports a shortened final candle closing exactly at
    15:30, matching what the exchange/data provider itself produces).

    Outside market hours (before today's open, after today's close, or on
    a weekend), the answer is the first candle of the next session --
    there is nothing to fetch before then.
    """
    ist = _to_ist(now or datetime.now(IST))

    if interval == "1d":
        _, close_dt = _session_bounds(ist)
        if ist < close_dt and is_trading_day(ist):
            return close_dt
        return _session_bounds(_next_trading_session_open(ist))[1]

    minutes = _INTERVAL_MINUTES.get(interval)
    if minutes is None:
        raise ValueError(f"unsupported interval for candle-close math: {interval!r}")

    if not is_market_open(ist):
        open_dt = _next_trading_session_open(ist)
        return open_dt + timedelta(minutes=minutes)

    open_dt, close_dt = _session_bounds(ist)
    elapsed_minutes = (ist - open_dt).total_seconds() / 60
    candles_elapsed = int(elapsed_minutes // minutes)
    candidate = open_dt + timedelta(minutes=minutes * (candles_elapsed + 1))
    return min(candidate, close_dt)
