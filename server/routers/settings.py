"""server/routers/settings.py -- user settings. The store's whitelist
(userdata.store.SETTING_SPECS) is the actual gatekeeper; unknown keys and
out-of-range values are rejected there with a 422."""

import sqlite3

from fastapi import APIRouter, Body, Depends

from server.deps import get_db
from userdata.store import get_settings, set_settings

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


@router.get("")
def read_settings(conn: sqlite3.Connection = Depends(get_db)):
    return get_settings(conn)


@router.put("")
def update_settings(updates: dict = Body(...), conn: sqlite3.Connection = Depends(get_db)):
    return set_settings(conn, updates)
