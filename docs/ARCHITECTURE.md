# Architecture

A technical overview of how TraderPilot AI is built, for developers who want to modify or extend it. For user-facing feature explanations, see [USER_GUIDE.md](USER_GUIDE.md) and [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md).

## Guiding principle: additive, never destructive

The application grew from a simple CLI tool (`cli.py`, `pipeline.py`, `indicators/`, `signals/`, `structure/`, `journal/`, `data/fetch.py`) into a full web platform. Throughout that growth, **the original modules were never rewritten** — every new capability (extended indicators, market structure, patterns, the confluence engine, risk management, the market-data-provider abstraction, the scanner) was built in new, additive packages that *import and reuse* the originals. `python cli.py report` still produces the same kind of output it always has, using the exact same core logic the web app's Trade Analysis page uses underneath its extra layers.

## High-level diagram

```
┌─────────────────────────────────────────────────────────┐
│  React SPA (Vite, dark UI)         http://127.0.0.1:5057 │
│  pages · design system · charts · animations              │
└──────────────────────────┬────────────────────────────────┘
                           │ REST (JSON, /api/v1/*)
┌──────────────────────────▼────────────────────────────────┐
│  FastAPI (server/) — thin routes, no business logic here   │
└──────┬──────────────┬───────────────┬──────────────────────┘
       │              │               │
┌──────▼─────┐ ┌──────▼──────┐ ┌──────▼──────────┐
│ pipeline.py│ │ analysis/   │ │ analytics/       │
│ (original, │ │ engine.py   │ │ (journal stats)  │
│ untouched) │ │ (wraps      │ └──────┬───────────┘
└──────┬─────┘ │  pipeline)  │        │
       │       └──────┬──────┘        │
┌──────▼──────────────▼───────┐ ┌─────▼──────────┐
│ original modules:           │ │ journal/store  │
│ data/fetch · indicators/ ·  │ │ (SQLite)       │
│ structure/ · signals/ ·     │ └────────────────┘
│ journal/ + additive:        │
│ indicators_ext/ · patterns/ │
│ structure_ext/ · risk/ ·    │
│ scanner/ · market_data/     │
└──────────────────────────────┘
```

## Frontend

- **Framework:** React 19 with `react-router-dom` (using `HashRouter`, so no server-side routing configuration is needed — every route lives after a `#`).
- **State:** `zustand` for small pieces of UI state (sidebar collapse, modals). Server data lives in a hand-built ~100-line stale-while-revalidate query layer (`lib/query.js`) — deliberately not a dependency like React Query, to keep the bundle small and the caching behavior fully readable.
- **Animation:** `framer-motion` for page transitions and card entrances.
- **Charts:** `lightweight-charts` for candlestick rendering.
- **Styling:** no CSS framework. A hand-built design system (`dashboard/frontend/src/design/tokens.css`) of CSS custom properties defines the dark, glass-morphism visual language — colors, blur, semantic buy/sell/wait tones.
- **Fonts:** Inter and JetBrains Mono, self-hosted via `@fontsource-variable/*` packages — zero CDN dependencies anywhere in the app, matching its fully-local design.
- **Build tool:** Vite. `npm run build` produces `dashboard/frontend/dist/`, a static bundle the FastAPI backend serves directly.

### Frontend folder structure

```
dashboard/frontend/src/
├── App.jsx              # Router + onboarding gate; every page is lazy-loaded
├── main.jsx              # React root
├── app/Shell.jsx           # Sidebar, topbar, animated page-transition outlet
├── design/tokens.css         # The entire visual design system as CSS variables
├── effects/                   # Canvas-based animated background
├── pages/                      # One file per route (Dashboard, MarketScanner, ScannerDetail,
│                                  MarketOverview, Watchlist, TradeAnalysis, Journal, Analytics,
│                                  Settings, Help, Onboarding)
├── ui/                          # Shared components: GlassCard, StatTile, VerdictTag, Tag,
│                                  Skeleton(Card), EmptyState, ErrorState, FreshnessBadge,
│                                  SymbolSearch, FilterBar, Gauge, OpportunityCard, Sparkline
├── charts/ChartPanel.jsx          # lightweight-charts candlestick wiring
├── state/store.js                  # zustand UI-state store
└── lib/
    ├── api.js                        # Thin fetch wrappers over every backend route
    ├── query.js                       # Stale-while-revalidate query/cache layer
    └── marketClock.js                  # NSE session-hours math (mirrors market_data/session.py)
```

### Routing

All routes are nested under a shared `Shell` layout except `/onboarding`, which renders full-screen outside it. Every page is `React.lazy`-loaded behind a `Suspense` skeleton fallback and wrapped in an `ErrorBoundary`, so a page-level crash never takes down the whole app and no route ever shows a blank screen while loading.

| Path | Page |
|---|---|
| `/` | Market Scanner (the app's landing page) |
| `/scanner/:ticker` | Scanner Detail |
| `/dashboard` | Dashboard |
| `/market` | Market Overview |
| `/watchlist` | Watchlist |
| `/analysis`, `/analysis/:ticker` | Trade Analysis |
| `/journal` | Journal |
| `/analytics` | Analytics |
| `/settings` | Settings |
| `/help` | Help |
| `/onboarding` | Onboarding (outside the Shell) |
| `*` | Redirects to `/` |

## Backend

- **Framework:** FastAPI, run via `uvicorn`. Entry point: `server/main.py`, launched with `python -m server.main`.
- **Binding:** hardcoded to `127.0.0.1` — never configurable to `0.0.0.0`. This is a deliberate, hardcoded safety choice, not a default that could be changed via an environment variable.
- **API docs disabled:** `docs_url`, `redoc_url`, `openapi_url` are all `None` — there is no `/docs` or `/redoc` page; this document and [API_REFERENCE.md](API_REFERENCE.md) are the API's documentation.
- **Security headers:** a middleware attaches a restrictive Content-Security-Policy (`default-src 'self'`, no remote origins allowed at all), `X-Content-Type-Options: nosniff`, and `Referrer-Policy: no-referrer` to every response.
- **Static file serving:** the built frontend is served from `dashboard/frontend/dist/`, with a path-traversal guard (`server/main.py`'s `serve_static_asset`) that resolves every requested path and verifies it stays within the dist directory before serving it. Unmatched client-side routes fall back to `index.html` (the SPA shell).
- **Error handling:** see [API_REFERENCE.md § Error format](API_REFERENCE.md#error-format) — one typed JSON envelope for every failure mode, registered in `server/errors.py`.
- **Routers:** every route is a "thin adapter" — parse input, call a service function, serialize the result. No business logic lives in a route handler. Routers live in `server/routers/`: `meta.py`, `watchlist.py`, `symbols.py`, `market.py`, `analysis.py`, `candles.py`, `journal.py`, `analytics.py`, `risk.py`, `settings.py`, `scanner.py`.

## Database

A **single local SQLite file**, `storage/journal.db`. No external or cloud database of any kind.

- **Original tables** (created by `journal/store.py`, unmodified throughout the project's growth):
  - `signals` — every fired BUY/SELL, with entry/stop/target prices, the rule conditions that fired, the explanation text, status (`OPEN`/`HIT_TARGET`/`HIT_STOP`), and outcome.
  - `trade_events` — automated in-trade actions (breakeven moves, scale-outs) tied to a signal.
- **Additive tables** (created by `userdata/store.py`, same `CREATE TABLE IF NOT EXISTS` pattern):
  - `watchlist` — the legacy flat Default watchlist (migrated once from `config.WATCHLIST`).
  - `settings` — user-configurable account/risk parameters.
  - `trade_notes` — journal notes, mistake tags, emotion tags, followed-plan flag, rating.
  - `analysis_snapshots` — an audit trail of every full analysis run (deduplicated per ticker/interval/candle).
  - `watchlists` / `watchlist_items` — the multi-watchlist system (Default, Favorites, Scanner Universe, and any user-created lists).
  - `recently_viewed` — tickers you've opened an analysis for recently.

Schema evolution uses small, guarded, idempotent migration functions (checking whether a column/table exists before altering) — there is no separate migration framework.

## Market Data Provider

- **Source:** Yahoo Finance, exclusively, via the free, keyless `yfinance` Python package. No API key exists anywhere in the codebase.
- **Abstraction:** `market_data/provider.py` defines an abstract `MarketDataProvider` interface (`get_history`, `get_quote`, `get_metadata`, `search_symbol`, `get_watchlist`); `market_data/providers/yahoo.py`'s `YahooProvider` is the only implementation. `market_data/registry.py` returns a singleton chosen by `config.MARKET_DATA_PROVIDER` (currently always `"yahoo"`). This abstraction exists so a future provider could be added without touching any analysis code — none currently exists beyond Yahoo.
- **The original CLI/pipeline path (`data/fetch.py`) deliberately does not use this abstraction** — it keeps a direct, hardwired connection to Yahoo, preserving the CLI's "always free, zero config" guarantee independent of whatever provider the web app might someday be configured to use.
- **Caching:** `market_data/cache.py`'s `CandleCache` is candle-boundary-aware — it computes, from real NSE session math (`market_data/session.py`), exactly when the next candle *should* close, and only refetches after that point (plus a small publish-lag buffer). Outside market hours nothing refetches at all.
- **Session math limitation:** NSE's regular Monday–Friday 09:15–15:30 IST session only — there is no exchange holiday calendar. A holiday is treated as a trading day (the safe failure mode: the cache waits for a candle that never arrives, serving last-known data rather than hammering Yahoo).

## Trading Engine

Two layers, deliberately kept separate:

1. **The rule engine** (`signals/rules.py`) — the original, simple, four-condition-per-side AND logic that is the *only* code path allowed to write a new signal to the journal. Unchanged since before the web app existed.
2. **The confluence engine** (`analysis/confluence.py`) — runs only in the web app (never the plain CLI), collects evidence across seven weighted, capped families (momentum, trend, volume, volatility, structure, patterns, and `market_context`), and produces the 0–100 confidence score and richer verdict context (including the NO_TRADE upgrade). It never overrides the rule engine's BUY/SELL/WAIT decision — only contextualizes it.

See [USER_GUIDE.md § Every Indicator](USER_GUIDE.md#every-indicator) and [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md) for the full breakdown of every indicator, structure detector, and pattern feeding this engine.

## Market Regime Detection

`regime/` (`classifier.py`, `inputs.py`, `engine.py`) computes a single, market-wide "what kind of day is this" read, shared by every ticker analysis rather than recomputed per ticker:

- **`regime/classifier.py`** — pure classification logic, three orthogonal reads: `direction_label` (Strong/Weak Bull/Bear Trend or Range Bound, from NIFTY+BANKNIFTY trend agreement and ADX), `volatility_label` (High/Normal/Low, from India VIX), `day_type_label` (Trend Day/Mean Reversion Day/Undetermined, from the opening session's move and whether it later reversed). A day can honestly be several of these simultaneously — they are not collapsed into one mutually-exclusive label.
- **`regime/inputs.py`** — pure derivations (VIX level, opening-session strength, universe breadth) over already-fetched data, mirroring `indicators_ext/gaps.py`'s shape.
- **`regime/engine.py`** — the only file that fetches: NIFTY and BANKNIFTY daily trend, India VIX, NIFTY's own intraday ADX/ATR%, and a **universe breadth** figure — the percentage of the scanned universe trending up minus trending down, computed via `scanner.snapshot.get_scan_snapshot()` (the same cheap, read-only, journal-safe pass the Scanner itself uses) across the full Scanner Universe, concurrently. This is TraderPilot's honest, own-universe approximation of NSE-wide advance/decline breadth — real exchange-wide breadth has no free data source, so it is never claimed to be anything other than what it actually measures. Cached for `config.REGIME_RESULT_TTL_SECONDS` (5 minutes by default) — recomputed at most once per window regardless of how many requests arrive.
- **Integration:** regime is computed exactly once per HTTP request, by the router (which has a real database connection), and threaded through `analyze()` and `scan_universe()` as plain, already-computed data — never fetched inside `analyze()` itself, since `analyze()`'s `conn` parameter is deliberately `None` on the Scanner's read-only path (see `scanner/engine.py`) and must stay that way. `analysis/confluence.py`'s `collect_evidence()` turns an agreeing/disagreeing regime into 1–2 `market_context` evidence items, capped by the same `CONFLUENCE_FAMILY_CAP` mechanism every other family uses.
- **API:** `GET /api/v1/market/regime` (see [API_REFERENCE.md](API_REFERENCE.md#market-overview)).
- **Frontend:** a regime banner at the top of the Market Scanner homepage.

## Risk Engine

`risk/` computes position sizing (`position.py`), stop-loss candidates (`stops.py`), and the in-trade management plan (`management.py`) — all pure functions of price data and the account settings in the `settings` table. See [USER_GUIDE.md § Risk Management](USER_GUIDE.md#risk-management) for the exact formulas.

## Journal

`journal/store.py` (schema + CRUD, original), `journal/evaluator.py` (walks open trades forward through new candles to detect stop/target hits), `journal/trade_manager.py` (automated breakeven/scale-out logic), `journal/stop_target.py` (the original stop/target computation reused verbatim by the risk engine's "support/resistance" stop candidate). All three integrate through `pipeline.get_ticker_snapshot()`, the single function that ever writes a signal.

## Caching

Four distinct cache mechanisms, each purpose-built:

| Cache | Location | TTL / invalidation | Used by |
|---|---|---|---|
| `SnapshotCache` | `dashboard/cache.py` | 60 seconds (`DASHBOARD_REFRESH_SECONDS`) | The core pipeline path (Dashboard, Market Overview, legacy routes) |
| `CandleCache` | `market_data/cache.py` | Candle-boundary-aware (real NSE session math) | The Scanner and any non-default-interval chart pull |
| `TTLCache` (quotes) | `scanner/engine.py` | 6 hours | Market cap / asset-type lookups for scanner tagging |
| Enrichment memo | `analysis/engine.py` | Keyed by `(ticker, interval, candle timestamp)` | Extended indicator/structure/pattern computation — a genuinely new candle is the only thing that invalidates it |

## Refresh logic

- **Server-side:** the caching layers above bound actual Yahoo Finance traffic regardless of how many browser tabs or requests are polling.
- **Client-side:** polling cadence is derived from real candle-close schedules (`lib/marketClock.js`), not flat timers — a page showing 5-minute candles polls more often than one showing 60-minute candles, and nothing polls while the browser tab is hidden.
- **Manual:** every data-bearing page shows a data-age/freshness indicator and, on some pages, a manual refresh action, so staleness is always shown honestly rather than hidden.

## API

Covered in full in [API_REFERENCE.md](API_REFERENCE.md). In summary: REST, JSON, versioned under `/api/v1`, one typed error envelope, no authentication (protected by loopback-only binding), thin routers with all logic in service modules.

## Folder structure (full)

```
trader pilot/
├── cli.py                    # Original CLI entry point
├── pipeline.py                 # Shared fetch → indicators → rules → explain → journal orchestration
├── config.py                     # Every tunable threshold in the app, in one file
├── data/fetch.py                   # The only file that calls yfinance directly for the CLI/pipeline path
├── indicators/                       # Original 5 indicators (RSI, MACD, SMA, VWAP, volume ratio)
├── signals/                            # rules.py (the trigger), explain.py (plain-English generation)
├── structure/                            # Original trend/support-resistance from swing points
├── journal/                                # store.py, evaluator.py, trade_manager.py, stop_target.py
├── indicators_ext/                           # 18 extended indicators + registry.py
├── structure_ext/                              # BoS/CHoCH, liquidity, order blocks, FVG, zones, trendlines
├── patterns/                                     # Candlestick + chart pattern detection
├── analysis/                                       # engine.py, confluence.py, narrative.py, trade_plan.py
├── risk/                                             # position.py, stops.py, management.py
├── analytics/                                          # metrics.py, equity.py, calendar.py, breakdown.py
├── market_data/                                          # provider.py, registry.py, session.py, cache.py, providers/yahoo.py
├── scanner/                                                # universe(_seed).py, snapshot.py, scoring.py, tags.py, engine.py, filters.py, long_term.py, beginner.py
├── regime/                                                   # classifier.py, inputs.py, engine.py -- market-wide regime detection
├── userdata/store.py                                         # Additive SQLite tables (watchlists, settings, notes, snapshots)
├── server/                                                     # FastAPI app: main.py, deps.py, serializers.py, errors.py, routers/
├── dashboard/
│   ├── cache.py                                                  # Generic TTLCache/SnapshotCache primitive
│   └── frontend/                                                   # Vite + React 19 SPA (see above)
├── tests/                                                            # ~24 test files
└── storage/journal.db                                                  # The one local SQLite file everything persists to
```

## Dependencies

- **Python:** `yfinance`, `pandas`, `numpy`, `fastapi`, `uvicorn[standard]`, `pytest`, `httpx` (test-only). See [requirements.txt](../requirements.txt) for exact version floors.
- **Frontend:** `react`, `react-dom`, `react-router-dom`, `zustand`, `framer-motion`, `lightweight-charts`, `@fontsource-variable/inter`, `@fontsource-variable/jetbrains-mono`; dev-only: `vite`, `oxlint`, `@vitejs/plugin-react`. See [package.json](../dashboard/frontend/package.json).

No LLM library, no cloud SDK, and no analytics/telemetry package exists anywhere in either dependency list.

## Testing

`pytest tests/ -v` runs the full backend test suite (indicators, structure, patterns, rules, journal, risk, analytics, scanner, API routes — deterministic, no live network calls in the vast majority of tests, matching the project's stated testing convention documented in `tests/test_scanner_api.py` and `tests/test_api_v1.py`).
