# API Reference

TraderPilot AI's backend is a local FastAPI application bound to `127.0.0.1:5057` (never reachable from another machine). This document covers every route it serves. There is no authentication — the API is protected purely by only listening on loopback.

All routes are read-mostly. The only user-initiated writes are to your own data: watchlists, settings, and journal notes. Signals (paper trades) are exclusively machine-written by the rule engine — no route lets you fabricate one.

## Conventions

- **Base URL:** `http://127.0.0.1:5057`
- **Format:** JSON in, JSON out, for every route.
- **Versioned surface:** `/api/v1/*` is the primary, actively-used surface described below.
- **Legacy surface:** a small set of unversioned `/api/*` routes (`/api/watchlist`, `/api/snapshot/{ticker}`, `/api/candles/{ticker}`, `/api/journal/open`, `/api/journal/history`) is preserved for backward compatibility with an earlier build of the dashboard. Prefer the `/api/v1` equivalents for anything new.
- **No API docs UI:** `docs_url`, `redoc_url`, and `openapi_url` are all disabled (`server/main.py`) — this document is the API's actual documentation.

## Error format

Every error response uses one typed envelope (`server/errors.py`):

```json
{
  "error": {
    "code": "FETCH_FAILED",
    "message": "human-readable description",
    "retryable": true
  }
}
```

| HTTP status | `code` | Meaning |
|---|---|---|
| 502 | `FETCH_FAILED` | Yahoo Finance fetch failed (network issue, rate limiting, bad ticker). `retryable: true`. |
| 422 | `VALIDATION` | Bad input — an invalid ticker format, an unknown settings key, an out-of-range value, an unknown scanner mode, etc. |
| 404 | `NOT_FOUND` | The requested resource (e.g. a universe ticker to remove) doesn't exist. |
| 500 | `INTERNAL` | An unexpected server error. The full traceback is written to the local server log only — never sent to the client. |

No route ever returns a raw HTML error page or an unhandled stack trace to the caller.

---

## Meta

### `GET /api/v1/meta/health`
Server/database liveness check.

### `GET /api/v1/meta/config`
Safe, public configuration values for display in the UI (thresholds, intervals, the standing disclaimer text). Does not expose anything sensitive — there is nothing sensitive to expose (no keys, no secrets exist in this app).

---

## Watchlist (legacy flat list)

The original, single "Default" watchlist API, kept for backward compatibility. Internally a thin wrapper over the "Default" list in the multi-watchlist system below.

| Route | Purpose |
|---|---|
| `GET /api/v1/watchlist` | List the Default watchlist. |
| `POST /api/v1/watchlist` | Add a ticker. Body: `{ "ticker": "RELIANCE.NS", "note": "optional" }`. |
| `DELETE /api/v1/watchlist/{ticker}` | Remove a ticker. |
| `PATCH /api/v1/watchlist/order` | Reorder. Body: `{ "tickers": ["A.NS", "B.NS", ...] }` (the full new order). |
| `GET /api/v1/watchlist/recent?limit=20` | Recently-viewed tickers (any ticker you've opened an analysis for, regardless of which list it's in). |
| `POST /api/v1/watchlist/recent/{ticker}` | Record a ticker as recently viewed. |

## Multi-watchlist system

Full CRUD for arbitrary named watchlists (the same mechanism backing "Default," "Favorites," and the Scanner's "Scanner Universe").

| Route | Purpose |
|---|---|
| `GET /api/v1/watchlists` | List all watchlists (id, name, sort order). |
| `POST /api/v1/watchlists` | Create one. Body: `{ "name": "My List" }`. |
| `PATCH /api/v1/watchlists/{watchlist_id}` | Rename. Body: `{ "name": "New Name" }`. |
| `DELETE /api/v1/watchlists/{watchlist_id}` | Delete (the three protected lists — Default, Favorites, Scanner Universe — cannot be deleted). |
| `GET /api/v1/watchlists/{watchlist_id}/items` | List a list's tickers. |
| `POST /api/v1/watchlists/{watchlist_id}/items` | Add a ticker. Body: `{ "ticker": "TCS.NS", "note": "optional" }`. |
| `DELETE /api/v1/watchlists/{watchlist_id}/items/{ticker}` | Remove a ticker. |
| `PATCH /api/v1/watchlists/{watchlist_id}/order` | Reorder items. |
| `PATCH /api/v1/watchlists/{watchlist_id}/items/{ticker}/pin` | Pin/unpin. Body: `{ "pinned": true }`. |

## Symbol search

### `GET /api/v1/symbols/search?q=reliance&limit=10`
Fuzzy search across equities, ETFs, indices, crypto, and futures via Yahoo Finance's free search endpoint. Returns a list of `{symbol, name, exchange, asset_type, currency, country, recent_price}` objects (the latter three are typically `null` — Yahoo's search payload doesn't include them).

---

## Market overview

### `GET /api/v1/market/overview`
The NIFTY index snapshot plus a mini-snapshot for every ticker on the Default watchlist: price, session change %, verdict, trend, sparkline data. Powers the Dashboard and Market Overview pages.

### `GET /api/v1/market/regime`
Today's market-wide regime read: `direction_label` (Strong/Weak Bull/Bear Trend or Range Bound), `volatility_label` (High/Normal/Low, from India VIX), `day_type_label` (Trend Day/Mean Reversion Day/Undetermined), each with its own reasoning sentences (`direction_reasons`, `volatility_reasons`, `day_type_reasons`), `suggested_strategies`/`caution_strategies` (drawn from the Scanner's existing strategy-tag vocabulary), `universe_breadth` (an honest, own-universe approximation of advance/decline breadth — never claimed to be real NSE-wide breadth), `vix_value`, `nifty_trend`, `banknifty_trend`, `adx_nifty`, and `error` (set only if core data couldn't be fetched at all). Cached process-wide for up to 5 minutes regardless of request volume — see [ARCHITECTURE.md § Market Regime Detection](ARCHITECTURE.md#market-regime-detection).

## Analysis

### `GET /api/v1/analysis/{ticker}?interval=15m`
The full, deep analysis for one ticker — the CLI's own always-15-minute analysis path, extended with the confluence engine, structure, patterns, risk, and narrative. **This is the one route that can write a new signal to the Journal** if the rule engine's four-condition trigger fires on this call. Response includes: verdict, confidence, entry/stop/targets/RR, reasoning (reasons/counter-arguments/invalidations), the full indicator matrix, structure and pattern detections, the risk/management plan, and the narrative explanation.

### `GET /api/v1/analysis/{ticker}/history`
Prior audit-trail entries for this ticker from the `analysis_snapshots` table (what the engine concluded at previous candles).

## Candles

### `GET /api/v1/candles/{ticker}?interval=15m&sessions=1`
OHLCV candle data for charting, plus support/resistance levels and any open-trade entry/stop/target lines to overlay.

---

## Journal

| Route | Purpose |
|---|---|
| `GET /api/v1/journal/open` | List currently open paper trades, each with its event timeline. |
| `GET /api/v1/journal/history` | List closed trades, each with its computed R-multiple. |
| `GET /api/v1/journal/trade/{trade_id}` | Full detail for one trade. |
| `GET /api/v1/journal/trade/{trade_id}/notes` | Get the note attached to a trade, if any. |
| `POST /api/v1/journal/trade/{trade_id}/notes` | Create/update a trade's note. Body: `{ "note": "text", "mistake_tags": ["chased_entry"], "emotion": "fomo", "followed_plan": false, "rating": 2 }`. See [GLOSSARY.md](GLOSSARY.md) for the fixed mistake-tag and emotion vocabularies. |

## Analytics

All figures are expressed in R-multiples, never currency (there is no share-count data in the journal to convert with).

| Route | Purpose |
|---|---|
| `GET /api/v1/analytics/summary` | Win rate, net R, profit factor, expectancy, average win/loss R, max drawdown, Sharpe ratio (only once ≥20 closed trades exist), streaks. |
| `GET /api/v1/analytics/equity` | Cumulative-R equity curve, in outcome order. |
| `GET /api/v1/analytics/calendar` | Per-day trade count and net R. |
| `GET /api/v1/analytics/distribution` | Histogram of realized R, zero-aligned bins. |
| `GET /api/v1/analytics/breakdown` | Performance sliced by ticker, by signal direction, by rule condition, and by mistake tag. |

## Risk

| Route | Purpose |
|---|---|
| `POST /api/v1/risk/position-size` | Pure calculator. Body: `{ "capital": 100000, "risk_pct": 0.01, "entry": 100, "stop": 98 }` → shares, capital allocation, risk amount. |
| `GET /api/v1/risk/status` | Current daily-loss-guard and open-exposure-guard status against your Settings thresholds. |

## Settings

| Route | Purpose |
|---|---|
| `GET /api/v1/settings` | Current settings values. |
| `PUT /api/v1/settings` | Update settings. Body: any subset of the keys in the table below. Unknown keys or out-of-range values are rejected with a 422 `VALIDATION` error — nothing is silently clamped. |

| Key | Type | Valid range | Default |
|---|---|---|---|
| `capital` | float | 1,000 – 1,000,000,000 | 100,000 |
| `risk_pct_per_trade` | float | 0.001 – 0.05 | 0.01 (1%) |
| `max_daily_loss_pct` | float | 0.005 – 0.2 | 0.03 (3%) |
| `max_open_trades` | int | 1 – 20 | 3 |
| `refresh_seconds` | int | 15 – 3600 | 30 |
| `onboarding_complete` | bool | — | false |
| `reduced_motion` | bool | — | false |

---

## Scanner

| Route | Purpose |
|---|---|
| `GET /api/v1/scanner/filters` | List every available strategy filter tag name. |
| `GET /api/v1/scanner/universe` | List the current Scanner Universe (default ~164 tickers). |
| `POST /api/v1/scanner/universe/{ticker}` | Add a ticker to the Scanner Universe. Returns `201`. |
| `DELETE /api/v1/scanner/universe/{ticker}` | Remove a ticker. Returns `404` `NOT_FOUND` if it wasn't in the universe. |
| `GET /api/v1/scanner/intraday?filters=Breakout&filters=Low+Risk` | Scan the universe in intraday mode (15m), optionally filtered (repeat the `filters` query param for each tag; multiple tags are AND-combined). |
| `GET /api/v1/scanner/swing?filters=...` | Same, in swing mode (daily candles). |
| `GET /api/v1/scanner/long-term?filters=...` | Same, in long-term thesis mode (no BUY/SELL/WAIT verdict — see [USER_GUIDE.md § Scanner](USER_GUIDE.md#scanner)). |
| `GET /api/v1/scanner/dashboard` | The Market Scanner landing page's 7 curated sections (Top Intraday/Swing/Long-Term Opportunities, Most Active, Highest Relative Volume, Recent Breakouts, Potential Reversals), computed from 3 underlying scans. |
| `GET /api/v1/scanner/{ticker}?mode=intraday` | Full single-ticker detail (`mode` is one of `intraday`, `swing`, `long_term`) — the complete analysis plus scanner score/tags and the beginner explanation layer. Ticker must match a validated format or this returns `422`. |

Every scan result's serialized JSON also carries a **Trade Quality** layer on top of the raw score: `stars` (1–5), `star_label` (Ignore/Weak/Good/Excellent/Elite), `elite_gate` (a `{condition: bool}` breakdown, only populated once a result reaches the Elite score band), `why_not_elite` (the specific failed condition, when 4-star), `why_higher_than_next` (a comparative sentence against the next-ranked result in the same sorted scan — only populated by `/intraday`, `/swing`, `/dashboard`, never the single-ticker `/{ticker}` route), `company_name`, `capital_required`, and `estimated_max_loss` (the last two from the existing position-size calculator, wired into every scan result using your account settings). See [USER_GUIDE.md § Scanner](USER_GUIDE.md#scanner) for what "Elite" actually requires.

**Important:** the Scanner's routes are entirely read-only with respect to the paper-trading Journal. Scanning the universe (even hundreds of tickers) never writes a signal — only `/api/v1/analysis/{ticker}` can do that.

---

## Legacy (unversioned) routes

Kept only for backward compatibility with the earlier dashboard build; functionally superseded by the `/api/v1` equivalents.

| Route | Equivalent to |
|---|---|
| `GET /api/watchlist` | Returns `{index, tickers}` from `config.py` directly (not the DB-backed list). |
| `GET /api/snapshot/{ticker}` | A single-ticker snapshot (base pipeline only, no confluence/structure/patterns). |
| `GET /api/candles/{ticker}?sessions=1` | Similar to `/api/v1/candles/{ticker}`. |
| `GET /api/journal/open` | Similar to `/api/v1/journal/open`. |
| `GET /api/journal/history` | Similar to `/api/v1/journal/history`, with `r_multiple` attached. |

## Example: calling the API directly

```bash
# Health check
curl http://127.0.0.1:5057/api/v1/meta/health

# Full analysis for a ticker
curl http://127.0.0.1:5057/api/v1/analysis/RELIANCE.NS | python3 -m json.tool

# Add a ticker to your watchlist
curl -X POST http://127.0.0.1:5057/api/v1/watchlist \
  -H "Content-Type: application/json" \
  -d '{"ticker": "TCS.NS"}'

# Update your risk settings
curl -X PUT http://127.0.0.1:5057/api/v1/settings \
  -H "Content-Type: application/json" \
  -d '{"risk_pct_per_trade": 0.015}'
```

See [ARCHITECTURE.md § API](ARCHITECTURE.md#api) for how these routes are implemented internally, and [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md) for what each underlying feature does.
