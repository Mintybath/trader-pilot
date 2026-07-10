"""
server/schemas.py

Pydantic request bodies -- every write endpoint validates shape and bounds
here BEFORE the store layer applies its own (stricter, whitelist-based)
validation. Two layers on purpose: schema errors give clients precise
messages; the store guarantees nothing invalid reaches disk even if a
future route forgets its schema.
"""

from pydantic import BaseModel, ConfigDict, Field


class WatchlistAdd(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticker: str = Field(min_length=1, max_length=20)
    note: str | None = Field(default=None, max_length=500)


class WatchlistOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tickers: list[str] = Field(min_length=1, max_length=100)


class TradeNoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field(default="", max_length=5000)
    mistake_tags: list[str] = Field(default_factory=list, max_length=10)
    emotion: str | None = None
    followed_plan: bool | None = None
    rating: int | None = Field(default=None, ge=1, le=5)


class PositionSizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entry_price: float = Field(gt=0)
    stop_price: float = Field(gt=0)
    capital: float | None = Field(default=None, gt=0)
    risk_pct: float | None = Field(default=None, gt=0, le=0.05)


class WatchlistCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)


class WatchlistRename(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)


class WatchlistItemAdd(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticker: str = Field(min_length=1, max_length=20)
    note: str | None = Field(default=None, max_length=500)


class WatchlistItemOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tickers: list[str] = Field(min_length=1, max_length=200)


class PinUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pinned: bool
