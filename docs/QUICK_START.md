# Quick Start

The fastest path from a fresh clone to a running app. For a fully detailed walkthrough of every step (including troubleshooting), see [USER_GUIDE.md § Installation](USER_GUIDE.md#installation).

## Prerequisites

- **Python 3.10+** (the codebase uses modern type-hint syntax such as `str | None`, which requires 3.10 or newer)
- **Node.js 18+** and **npm** (for building the React frontend)
- Internet access (to install dependencies and to fetch free market data from Yahoo Finance at runtime)
- No API keys, no accounts, no paid services of any kind are required anywhere in this stack.

## 1. Clone and enter the project

```bash
git clone <your-fork-or-clone-url>
cd "trader pilot"
```

## 2. Set up the Python backend

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

This installs `yfinance`, `pandas`, `numpy`, `fastapi`, `uvicorn`, `pytest`, and `httpx` — the complete backend dependency set (see [requirements.txt](../requirements.txt)).

## 3. Build the frontend

```bash
cd dashboard/frontend
npm install
npm run build
cd ../..
```

This produces `dashboard/frontend/dist/`, a static build that the backend serves directly — you do not need Node.js running at all for day-to-day use after this one-time build.

## 4. Start the server

From the project root:

```bash
python -m server.main
```

Open **http://127.0.0.1:5057** in your browser. The server binds to `127.0.0.1` (localhost) only — it is never reachable from another machine on your network.

## 5. First-run onboarding

On first launch you'll land on an 8-step onboarding flow explaining tickers, timeframes, confidence, stop-losses, risk, trade management, and journaling. You can skip it at any time and replay it later from **Settings → Replay onboarding**.

After onboarding, you land on the **Market Scanner** — the application's home page.

## Alternative: the original command-line tool

TraderPilot AI's web app sits on top of an older CLI that still works identically:

```bash
python cli.py report
```

This prints a one-shot, plain-text analysis of your watchlist to the terminal and logs any fired signal to the same local journal the web app uses. See [USER_GUIDE.md § Feature Reference](USER_GUIDE.md#feature-reference) for details on how the CLI and the web app relate.

## Alternative: frontend development mode

If you intend to modify the React frontend, run the backend as in step 4, then in a second terminal:

```bash
cd dashboard/frontend
npm run dev
```

Open **http://localhost:5173** instead. Vite's dev server proxies `/api/*` requests to the FastAPI backend on port 5057 (see `dashboard/frontend/vite.config.js`), so no CORS configuration is needed.

Both launch profiles (`traderpilot` for the backend, `dashboard-dev` for the Vite dev server) are pre-configured in [.claude/launch.json](../.claude/launch.json) if you are driving the app through Claude Code's preview tools.

## Verifying it's working

```bash
curl http://127.0.0.1:5057/api/v1/meta/health
```

should return a JSON success response. If it doesn't, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## What's next

- Read [USER_GUIDE.md § First Launch](USER_GUIDE.md#first-launch) to understand exactly what you'll see.
- Walk through [FIRST_TRADE_WALKTHROUGH.md](FIRST_TRADE_WALKTHROUGH.md) to see a complete example trade end-to-end.
- Skim [GLOSSARY.md](GLOSSARY.md) if any term on screen is unfamiliar.
