# Changelog

TraderPilot AI's build history, grouped by development phase. Each entry reflects an actual commit in the project's git history — nothing here is a forward-looking promise (see [ROADMAP-style future ideas in USER_GUIDE.md § Feature Reference](USER_GUIDE.md#feature-reference) for anything not yet built).

## Personal Coach (2026-07-12)

Phase 6 (final phase) of "Elite Advisor v2" — real coaching over the journal: genuine auto-detection where the data supports it, honest reliance on the user's own mistake tags everywhere else.

- **`analytics/coach.py`** (sibling to `analytics/breakdown.py`, reusing its `by_mistake_tag()` output as a base):
  - `counter_trend_rate()` — the one new auto-detected pattern: compares each closed trade's direction against its `trend_at_entry` (Phase 4's column) to find counter-trend entries, with their combined net-R cost, honestly excluding trades logged before that column existed.
  - `mistake_trend()` — adds a recency dimension to the existing mistake-tag breakdown (most-recent-10 vs. prior-10 trades per tag) to show whether a self-tagged habit is improving or worsening, not just how costly it's been overall.
  - `top_coaching_insight()` — headlines the single highest-net-R-impact pattern (auto-detected or tagged) across both, or an honest "nothing found is costing you R yet" when there's nothing to flag.
- **`GET /api/v1/analytics/coach`** — new endpoint.
- **Frontend** — a "Personal Coach" section on the Analytics page, below the existing breakdown tables.
- **14 new deterministic tests** (`tests/test_coach.py`).

This closes out the "Elite Advisor v2" initiative's six phases: Market Regime Detection, Trade Quality/Star Rating, Risk Engine Hard Gating, Live Trade Assistant + Entry-Context Capture, NO TRADE Day-Level Engine, and Personal Coach — each independently tested, verified live, and committed in sequence. Full suite: 394 passed.

## NO TRADE Day-Level Engine (2026-07-12)

Phase 5 of "Elite Advisor v2" — a single, prominent "Today's Recommendation" (TRADE/NO_TRADE) for the whole session, distinct from any one ticker's own per-candle verdict.

- **`scanner/day_verdict.py::day_recommendation()`** — pure aggregation over already-computed scan results (no new fetch, no new scoring): TRADE when the best star rating found across a combined intraday + swing scan reaches 4+ stars (Excellent/Elite); otherwise NO_TRADE. Names the specific best-available result either way, with today's regime appended as supporting color — never the sole trigger, since a qualifying setup is never vetoed by a poor regime read.
- **`GET /api/v1/scanner/dashboard`** gains a `day_recommendation` field, computed from the same two scans the dashboard already runs.
- **Frontend** — a banner at the very top of the Market Scanner homepage, above the regime banner.
- **10 new deterministic tests** (`tests/test_day_verdict.py`).

Verified live: correctly identified a real 4-star "Excellent" result (HCLTECH.NS) and recommended TRADE with the exact reasoning, confirming the full pipeline end to end.

## Live Trade Assistant + Entry-Context Capture (2026-07-12)

Phase 4 of "Elite Advisor v2" — a plain-English read of whether an open trade's original trend context still holds, without adding any new auto-exit behavior.

- **`journal/store.py`** — one deliberate, minimal, additive column on the previously-untouched `signals` table: `trend_at_entry` (nullable, guarded idempotent migration matching the exact pattern already used for `original_stop_price`). `log_signal()` gains an appended, keyword-defaulted `trend_at_entry` parameter.
- **`pipeline.get_ticker_snapshot()`** — passes its already-computed `trend` variable through at logging time; zero new computation, and deliberately scoped down from the original plan's multi-factor design (trend + ADX + relative-volume at entry) to just trend, since ADX/RVOL are extended indicators the base CLI/pipeline path was never going to depend on — keeping the shared CLI/web orchestration module's dependency footprint minimal.
- **`journal/trade_manager.thesis_status()`** — new pure function, sibling to (never a modification of) the existing `decide()`: compares entry-time trend against a freshly-read current trend, returning "improving"/"weakening"/"unchanged"/"unknown". Purely descriptive — the automated manager remains the only thing that can close a trade or move its stop.
- **API** — `GET /api/v1/journal/open` and `GET /api/v1/journal/trade/{id}` (for still-open trades) now carry `thesis_status`, reusing `scanner.snapshot.get_scan_snapshot()` (read-only, shares the existing chart-interval candle cache) for the live trend read.
- **Frontend** — a Trade Assistant note on the Dashboard's open-trades panel, the Journal's open-trades list, and the trade detail drawer.
- **15 new deterministic tests**: 11 for `thesis_status()` itself (`tests/test_thesis_status.py`), plus 4 integration tests (`tests/test_api_v1.py`) monkeypatching the trend lookup to verify the API wiring without touching the network — added after discovering the existing test fixture's one open trade was never actually exercised via `/journal/open` or `/journal/trade/{id}` by any prior test, which would have left this specific live-fetch code path completely unverified.

## Risk Engine Hard Gating (2026-07-12)

Phase 3 of "Elite Advisor v2" — the daily-loss and max-open-trades limits stop being advisory-only and become real gates on the one path that ever journals a signal.

- **`pipeline._risk_gate_block_reason(conn)`** — reuses `risk.position`'s existing `daily_loss_status()`/`open_exposure_status()` calculators verbatim (no new risk math), reading the account's real settings directly rather than threading a new parameter through every caller, so the gate can never be silently bypassed by a call site that forgot to pass settings.
- **`pipeline.get_ticker_snapshot()`** — checks the gate immediately before its existing `log_signal()` call. If blocked, the signal is fully evaluated and explained as before, but not journaled; `TickerSnapshot.blocked_reason` carries the specific reason, surfaced in the CLI report, the API (`serialize_analysis`/`serialize_ticker_snapshot`), and a new banner on the Trade Analysis page.
- **Deliberately not gated:** sector exposure and leverage — no sector metadata exists anywhere in this codebase, and this app never models margin (position sizing is always capped at cash-affordable shares). A fake gate on a limit that can't actually be evaluated would be worse than no gate at all; documented as a known, deliberate gap.
- **10 new deterministic tests** (`tests/test_pipeline_risk_gate.py`) against a real in-memory database — clean state, daily-loss breach, prior-day exclusion, wins-don't-count, open-exposure breach, priority between the two checks, and a regression guard proving the gate itself never writes a signal.

## Trade Quality / Star Rating Layer (2026-07-12)

Phase 2 of "Elite Advisor v2" — an explicit, gated ★☆☆☆☆–★★★★★ quality rating on top of the Scanner's existing 0–100 score, plus previously-computed-but-unwired risk numbers now shown on every card.

- **`scanner/quality.py`** — `star_rating()` (Elite requires trend/volume/regime agreement, acceptable risk-reward, no nearby opposing level, and no major counter-argument — not just a high score) and `compare_to_next()` ("why does this stock rank above the next one").
- **`scanner/engine.py`** — wired `risk.position.position_size()` into every scan result (`capital_required`, `estimated_max_loss`, using your actual account settings) and `market_data`'s metadata lookup for `company_name` — both previously computed elsewhere in the app but never surfaced on scan results.
- **Frontend** — a star badge and company name on every `OpportunityCard`; a "Why this stock?" panel on Scanner Detail showing the full Elite-gate breakdown.
- **19 new deterministic tests** (`tests/test_scanner_quality.py`) covering every gate condition individually, plus `compare_to_next`.

## Market Regime Detection (2026-07-11)

Phase 1 of the "Elite Advisor v2" initiative — a market-wide regime read shared across every ticker analysis, feeding a new `market_context` evidence family in the confluence engine.

- **`regime/` package** — `classifier.py` (pure, three-orthogonal-axis classification: direction/volatility/day-type, each with plain-English reasoning), `inputs.py` (VIX level, opening-session strength, universe breadth — pure derivations, no network), `engine.py` (the one file that fetches NIFTY/BANKNIFTY/India VIX and computes universe breadth via the Scanner's own read-only snapshot path, cached 5 minutes process-wide).
- **`analysis/confluence.py`** — added `market_context` as a seventh evidence family, capped by the existing per-family mechanism; `collect_evidence()` gained an appended, keyword-defaulted `regime` parameter so no existing caller broke.
- **Regime threaded through as data, never fetched inside `analyze()`** — computed once per HTTP request by the router (which has a real database connection) and passed down through `scan_universe()`/`_scan_one()` as plain data, preserving the Scanner's structural guarantee that its analysis path never touches the database.
- **`GET /api/v1/market/regime`** — the new endpoint; a regime banner now sits at the top of the Market Scanner homepage.
- **36 new deterministic tests** (`tests/test_regime.py`) covering the classifier, the derivation functions, and the confluence integration — zero network dependency, matching this project's established testing convention.

## Market Scanner & Trade Copilot (2026-07-10)

Added a universe-wide opportunity scanner as a new landing page, plus the beginner-facing explanation layer that supports it.

- **`scanner/` test suite** — 32 deterministic tests, zero network dependency.
- **Frontend: Market Scanner landing page** — the new application home page, with curated opportunity sections and a filterable full-universe browser.
- **`server/routers/scanner.py`** — the full Market Scanner API (`/api/v1/scanner/*`).
- **`scanner/engine.py` + `filters.py`** — concurrent scan orchestration (`ThreadPoolExecutor`) and AND-semantics strategy-tag filtering.
- **`scanner/long_term.py` + `beginner.py`** — the daily investment-thesis analysis mode and the plain-English "Explain Like I'm New" / trade-plan-checklist / "Learn" content layer.
- **`scanner/` core** — the curated default universe (`universe_seed.py`), the read-only scan snapshot path (`snapshot.py`, structurally unable to write to the journal), opportunity scoring (`scoring.py`), and strategy tags (`tags.py`).
- **Fix: `analysis/engine.py` interval hardcoding** — a prerequisite fix so the same ticker could be safely analyzed at two different intervals (15m intraday vs. daily swing/long-term) within the same running process without one interval's cached result leaking into the other.

## Market Data Layer Redesign (2026-07-10)

Replaced the single-hardcoded-ticker, single-provider assumption baked into the original dashboard with a proper abstraction layer, without touching the trading engine at all.

- **Redesign market data layer** — a `MarketDataProvider` abstraction (`market_data/provider.py`), the `YahooProvider` implementation, global symbol search, a multi-watchlist system (Default / Favorites / Scanner Universe / user-created lists, all backed by the same schema), and candle-boundary-aware caching (`CandleCache`) that refetches only when a real new candle should exist rather than on a flat timer.

## TraderPilot AI — the web platform build (2026-07-09 to 2026-07-10)

Grew the original CLI tool into a full local web application, in nine phases, without modifying any of the original CLI/pipeline/indicator/signal/journal logic.

- **Phase 9: Hardening** — onboarding transition-animation fix, README for TraderPilot AI, verified live end-to-end.
- **Phases 6–8: Frontend** — the full design system, application shell, all 8 original pages (Dashboard, Market Overview, Watchlist, Trade Analysis, Journal, Analytics, Settings, Help), and the 8-step animated onboarding flow.
- **Phase 5: Full `/api/v1` surface** — the complete versioned REST API, plus the `analytics/` package (summary, equity curve, calendar, distribution, breakdown).
- **Phase 4: Analysis engine** — the confluence scoring engine, deterministic narrative generation, trade planning (`analysis/`), the risk package (`risk/`), and the additive `userdata` SQLite store.
- **Phase 3: Market structure & patterns** — `structure_ext/` (swing-point labeling, Break of Structure/Change of Character, liquidity zones, order blocks, fair value gaps, supply/demand zones, trendlines) and `patterns/` (candlestick and chart pattern detection).
- **Phase 2: Extended indicators** — `indicators_ext/`, 18 additional indicators plus a registry, each tested against hand-computed analytic values.
- **Phase 1: FastAPI server** — replaced the original Flask dashboard with FastAPI, at full route parity, adding a Content-Security-Policy, security headers, and a static-file path-traversal guard.
- **Baseline** — the existing Trader Pilot CLI and Flask dashboard, as they stood before the TraderPilot AI build began. This is the pre-existing tool the entire project above was built on top of.

## Original Trader Pilot CLI (pre-existing baseline)

The foundation everything above extends. A local, zero-cost command-line tool (`python cli.py report`) for testing a small, explicit rule-based BUY/SELL/WAIT signal system on paper, using free ~15–20-minute-delayed NSE data via `yfinance`. Included: the five original indicators (RSI, MACD, SMA, VWAP, volume ratio), trend/support-resistance detection, the four-condition rule engine, plain-English explanation generation, a SQLite paper-trading journal, and an automated in-trade manager (breakeven moves, scale-outs) — all of which remain in the application, completely unmodified, today.

---

*This changelog is derived from the project's git commit history. For what's planned but not yet built, there is no roadmap document in this release — every capability described in [USER_GUIDE.md](USER_GUIDE.md) and [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md) reflects the application exactly as it exists in the codebase today.*
