"""
server/routers/symbols.py

Symbol search -- the one genuinely new market-data capability this project
didn't have before. Thin adapter over market_data.registry.get_provider():
this route has no idea it's talking to Yahoo specifically, and neither does
anything else that calls it.
"""

from dataclasses import asdict

from fastapi import APIRouter, Query

from market_data.registry import get_provider

router = APIRouter(prefix="/api/v1/symbols", tags=["symbols"])


@router.get("/search")
def search(q: str = Query(min_length=1, max_length=80), limit: int = Query(default=10, ge=1, le=25)):
    results = get_provider().search_symbol(q, limit=limit)
    return {"query": q, "results": [{**asdict(r), "asset_type": r.asset_type.value} for r in results]}
