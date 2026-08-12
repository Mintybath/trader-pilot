"""server/routers/meta.py -- health check and safe public config."""

from fastapi import APIRouter, Depends
from supabase import Client

import config
from server.deps import get_db
from userdata.store import EMOTIONS, MISTAKE_TAGS

router = APIRouter(prefix="/api/v1/meta", tags=["meta"])


@router.get("/health")
def health(conn: Client = Depends(get_db)):
    conn.table("settings").select("key").limit(1).execute()
    return {"status": "ok", "app": "TraderPilot AI", "db": "ok"}


@router.get("/config")
def public_config():
    """Read-only config the UI displays (thresholds, intervals, vocabularies).
    Never secrets -- there are none in this project by design."""
    return {
        "index_ticker": config.INDEX_TICKER,
        "interval": config.INTERVAL,
        "chart_intervals": ["5m", "15m", "60m", "1d"],
        "rule_thresholds": {
            "rsi_bullish_cross": config.RSI_BULLISH_CROSS,
            "rsi_bearish_cross": config.RSI_BEARISH_CROSS,
            "volume_spike_multiplier": config.VOLUME_SPIKE_MULTIPLIER,
        },
        "confidence_bands": {"high": config.CONFIDENCE_HIGH, "moderate": config.CONFIDENCE_MODERATE},
        "adx_chop_threshold": config.ADX_CHOP_THRESHOLD,
        "mistake_tags": list(MISTAKE_TAGS),
        "emotions": list(EMOTIONS),
        "disclaimer": (
            "Paper analysis only. Data is free and delayed ~15-20 minutes. TraderPilot AI never "
            "executes trades and never predicts profits -- confidence measures evidence agreement."
        ),
    }
