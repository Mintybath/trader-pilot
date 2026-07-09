"""
risk/position.py

Position sizing and account-level risk guards. All pure functions: capital
and limits come in as arguments (the dashboard passes the user's settings;
defaults come from config.py), numbers and rationale come out.

The core rule is fixed-fractional sizing, the standard discipline
framework: risk a fixed small fraction of capital per trade, derived from
the stop distance -- position size falls out, it is never chosen directly.
"""

from dataclasses import dataclass

from config import (
    DEFAULT_CAPITAL,
    DEFAULT_MAX_DAILY_LOSS_PCT,
    DEFAULT_MAX_OPEN_TRADES,
    DEFAULT_RISK_PCT_PER_TRADE,
)


@dataclass
class PositionPlan:
    """Everything the position-size calculator concluded, with the inputs
    echoed back so the UI can show the arithmetic, not just the answer."""

    shares: int
    risk_amount: float  # capital actually at risk if the stop is hit
    risk_pct: float  # as a fraction of capital
    stop_distance: float  # per-share risk
    capital_allocated: float  # shares * entry
    allocation_pct: float  # of capital
    capped_by_capital: bool  # True when affordable shares < risk-derived shares
    note: str


def position_size(
    entry_price: float,
    stop_price: float,
    capital: float = DEFAULT_CAPITAL,
    risk_pct: float = DEFAULT_RISK_PCT_PER_TRADE,
) -> PositionPlan:
    """
    shares = floor(capital * risk_pct / |entry - stop|), then capped by
    what the capital can actually buy (no margin anywhere in this tool).
    """
    if entry_price <= 0:
        raise ValueError("entry_price must be positive")
    stop_distance = abs(entry_price - stop_price)
    if stop_distance == 0:
        raise ValueError("stop cannot equal entry -- there is no defined risk to size against")

    risk_budget = capital * risk_pct
    risk_shares = int(risk_budget / stop_distance)
    affordable_shares = int(capital / entry_price)
    shares = min(risk_shares, affordable_shares)
    capped = affordable_shares < risk_shares

    risk_amount = shares * stop_distance
    allocated = shares * entry_price

    if shares == 0:
        note = (
            f"Stop distance {stop_distance:.2f} is too wide for this capital and risk budget "
            f"({risk_budget:.2f}) -- even 1 share would risk more than allowed. Skip or widen the budget."
        )
    elif capped:
        note = (
            f"Sized by capital, not risk: {risk_shares} shares fit the {risk_pct:.1%} risk budget "
            f"but only {affordable_shares} are affordable without margin."
        )
    else:
        note = (
            f"{shares} shares puts {risk_amount:.2f} at risk ({risk_amount / capital:.2%} of capital) "
            f"with a {stop_distance:.2f} stop distance."
        )

    return PositionPlan(
        shares=shares,
        risk_amount=risk_amount,
        risk_pct=risk_amount / capital if capital > 0 else 0.0,
        stop_distance=stop_distance,
        capital_allocated=allocated,
        allocation_pct=allocated / capital if capital > 0 else 0.0,
        capped_by_capital=capped,
        note=note,
    )


def daily_loss_status(
    todays_closed_r: list[float],
    capital: float = DEFAULT_CAPITAL,
    risk_pct: float = DEFAULT_RISK_PCT_PER_TRADE,
    max_daily_loss_pct: float = DEFAULT_MAX_DAILY_LOSS_PCT,
) -> dict:
    """
    Account-level circuit breaker, in R terms (this tool journals R, not
    rupees -- see pipeline.compute_r_multiple): each -1R day-trade loss is
    assumed to have risked `risk_pct` of capital.

      {"realized_r", "realized_loss_pct", "limit_pct", "breached",
       "remaining_trades_at_full_risk", "note"}
    """
    realized_r = sum(todays_closed_r)
    realized_loss_pct = -realized_r * risk_pct if realized_r < 0 else 0.0
    breached = realized_loss_pct >= max_daily_loss_pct
    remaining_budget_pct = max(0.0, max_daily_loss_pct - realized_loss_pct)
    remaining_trades = int(remaining_budget_pct / risk_pct) if risk_pct > 0 else 0

    if breached:
        note = (
            f"Daily loss limit hit: {realized_loss_pct:.2%} lost vs the {max_daily_loss_pct:.2%} limit. "
            "The disciplined action is to stop for the day -- revenge trades are how bad days become bad weeks."
        )
    else:
        note = (
            f"Today: {realized_r:+.2f}R realized. {remaining_trades} more full-risk trade(s) "
            f"fit inside the {max_daily_loss_pct:.2%} daily loss limit."
        )

    return {
        "realized_r": realized_r,
        "realized_loss_pct": realized_loss_pct,
        "limit_pct": max_daily_loss_pct,
        "breached": breached,
        "remaining_trades_at_full_risk": remaining_trades,
        "note": note,
    }


def open_exposure_status(open_trade_count: int, max_open_trades: int = DEFAULT_MAX_OPEN_TRADES) -> dict:
    """Concurrent-position guard: every open trade is another `risk_pct`
    of capital that can be lost simultaneously in a broad move."""
    at_limit = open_trade_count >= max_open_trades
    note = f"{open_trade_count} of {max_open_trades} concurrent positions in use"
    note += " -- at the limit; a new signal should be passed on, not squeezed in." if at_limit else "."
    return {
        "open_trades": open_trade_count,
        "max_open_trades": max_open_trades,
        "at_limit": at_limit,
        "note": note,
    }
