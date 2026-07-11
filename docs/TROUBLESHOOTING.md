# Troubleshooting

Solutions to common problems, grouped by where they occur. For conceptual questions rather than error conditions, see [FAQ.md](FAQ.md).

## Installation

### `pip install -r requirements.txt` fails

- Confirm you're using **Python 3.10 or newer** (`python3 --version`) — the codebase uses modern type-hint syntax (`str | None`) that older interpreters can't parse.
- Confirm your virtual environment is activated (`source .venv/bin/activate`) before installing — installing into your system Python can cause permission errors or version conflicts with other projects.

### `npm install` or `npm run build` fails in `dashboard/frontend`

- Confirm you're running the command **inside `dashboard/frontend`**, not the project root — there is no `package.json` at the repo root.
- Confirm your Node.js version is 18 or newer (`node --version`).
- Delete `dashboard/frontend/node_modules` and `package-lock.json` and re-run `npm install` if you see dependency-resolution errors after switching branches or Node versions.

### The frontend build succeeds but the app shows a JSON error page instead of the UI

If you see:

```json
{"error": "frontend not built yet -- run `npm run build` in dashboard/frontend, ..."}
```

This means the backend is looking for `dashboard/frontend/dist/index.html` and it doesn't exist yet. Run `npm run build` inside `dashboard/frontend` (see [QUICK_START.md](QUICK_START.md)), then restart `python -m server.main`.

## Starting the server

### `python -m server.main` fails with `ModuleNotFoundError`

Run the command **from the project root** (the directory containing `config.py` and `pipeline.py`), not from inside `server/`. Also confirm your virtual environment is activated and `pip install -r requirements.txt` completed successfully.

### The server starts but `http://127.0.0.1:5057` doesn't load

- Confirm the terminal running `python -m server.main` shows no startup errors and is still running (it should print `Uvicorn running on http://127.0.0.1:5057`).
- Try `http://127.0.0.1:5057` explicitly rather than `localhost:5057` — some systems resolve `localhost` differently.
- Check nothing else is already using port 5057: `lsof -i :5057` (macOS/Linux) — if another process holds the port, stop it or change `DASHBOARD_PORT` in `config.py` and restart.

### Port 5057 (or 5173 for the dev server) is already in use

Another process — possibly a previous, still-running instance of TraderPilot AI — is bound to that port. Find and stop it:

```bash
lsof -i :5057        # find the process ID (PID)
kill <PID>            # stop it
```

Then restart `python -m server.main`.

## Data and the Scanner

### Rate limiting / "Too Many Requests"

Yahoo Finance's free tier applies rate limiting under heavy usage. This is an **external, temporary condition**, not a bug in TraderPilot AI — it can affect any page, including the Dashboard's single-ticker requests, not just the Scanner. Symptoms:

- Errors mentioning "Too Many Requests" or "Rate limited" in a scan result or analysis page.
- Multiple tickers erroring at once during a large scan.

**Fix:** wait a few minutes before retrying. The application's caching layers (see [ARCHITECTURE.md § Caching](ARCHITECTURE.md#caching)) already minimize redundant requests, but very large or very frequent full-universe scans are the most likely trigger. If you've customized the Scanner Universe to be very large, consider trimming it.

### "Fetch failed" for a specific ticker

- Double-check the ticker format — NSE equities need the `.NS` suffix (e.g. `RELIANCE.NS`, not `RELIANCE`).
- The symbol may not exist on Yahoo Finance, or may have been delisted/renamed.
- This can also be a symptom of rate limiting (above) if it's happening across many tickers at once, not just one.

### A page shows stale data

By design — the server caches market data for up to 60 seconds by default (see [ARCHITECTURE.md § Caching](ARCHITECTURE.md#caching)), and outside NSE market hours (09:15–15:30 IST, Monday–Friday) no new candles exist to fetch at all, so data simply doesn't change. Every data-bearing page shows a data-age indicator so staleness is always visible, not hidden.

### A scan of the full universe is slow

A cold scan of the default ~164-symbol universe can take anywhere from under a second (if recently cached) to around a minute, since fetching real market data for that many tickers takes real network time even with concurrent fetching. Repeat scans within the same candle window are much faster because of the shared candle cache. If it seems abnormally slow every time, check for rate limiting (above).

## The Journal

### A signal I expected to fire didn't appear in the Journal

Only `GET /api/v1/analysis/{ticker}` (the Trade Analysis page, or the CLI) can write a signal, and only when **all four** of the rule engine's conditions are true simultaneously on the latest candle (see [USER_GUIDE.md § Every Indicator](USER_GUIDE.md#every-indicator)). Scanning the Market Scanner never writes signals, even for tickers on your own watchlist — you must visit Trade Analysis (or run the CLI) for the specific ticker to trigger a real, journaled evaluation.

### The same trade appears logged only once even though I refreshed many times

This is intentional idempotency — the same candle for the same ticker is never logged twice. Refreshing repeatedly is safe.

## Settings

### `PUT /api/v1/settings` (or the Settings page) rejects my change

Settings are validated against a fixed whitelist with type and range checks (see [API_REFERENCE.md § Settings](API_REFERENCE.md#settings) for the exact valid ranges). A value outside the allowed range, or an unrecognized key, is rejected outright with a 422 error rather than being silently clamped — adjust the value to fall within the documented range.

## Tests

### `pytest tests/ -v` fails after you've made code changes

Compare the failure against a clean baseline (`git stash` your changes, re-run, then `git stash pop`) to confirm whether the failure pre-existed. The test suite is designed to stay green at all times and to run without live network access — a failure that only happens with your changes applied indicates a regression in the change itself, not an environment issue.

## Still stuck?

- Re-check [QUICK_START.md](QUICK_START.md) and [USER_GUIDE.md § Installation](USER_GUIDE.md#installation) step by step.
- Check the terminal running `python -m server.main` for a logged traceback — unexpected server errors are always logged locally even though the client only sees a generic message (see [API_REFERENCE.md § Error format](API_REFERENCE.md#error-format)).
- Review [FAQ.md](FAQ.md) for conceptual questions about how a feature is supposed to behave.
