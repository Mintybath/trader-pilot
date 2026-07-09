"""server/routers/risk.py -- the standalone position-size calculator and the
account-level risk status (daily loss guard, open exposure)."""

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends

from journal.store import get_all_trades, get_open_trades
from pipeline import compute_r_multiple
from risk.position import daily_loss_status, open_exposure_status, position_size
from server.deps import get_db
from server.schemas import PositionSizeRequest
from userdata.store import get_settings

router = APIRouter(prefix="/api/v1/risk", tags=["risk"])


@router.post("/position-size")
def calculate_position(body: PositionSizeRequest, conn: sqlite3.Connection = Depends(get_db)):
    settings = get_settings(conn)
    plan = position_size(
        entry_price=body.entry_price,
        stop_price=body.stop_price,
        capital=body.capital if body.capital is not None else settings["capital"],
        risk_pct=body.risk_pct if body.risk_pct is not None else settings["risk_pct_per_trade"],
    )
    return plan.__dict__


@router.get("/status")
def risk_status(conn: sqlite3.Connection = Depends(get_db)):
    settings = get_settings(conn)
    today = date.today().isoformat()

    todays_r = [
        compute_r_multiple(t)
        for t in get_all_trades(conn)
        if t["status"] != "OPEN"
        and (t["outcome_timestamp"] or "").startswith(today)
        and compute_r_multiple(t) is not None
    ]

    return {
        "daily_loss": daily_loss_status(
            todays_r,
            capital=settings["capital"],
            risk_pct=settings["risk_pct_per_trade"],
            max_daily_loss_pct=settings["max_daily_loss_pct"],
        ),
        "exposure": open_exposure_status(len(get_open_trades(conn)), settings["max_open_trades"]),
    }
