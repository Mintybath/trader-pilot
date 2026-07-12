# Frequently Asked Questions

For step-by-step problem solving, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md). This page answers conceptual and "how does this work" questions.

## General

**Is TraderPilot AI a broker, or does it place real trades?**
No. There is no broker integration anywhere in the codebase. Every "trade" is a row in a local SQLite database on your own machine — a paper-trading record. TraderPilot AI cannot buy or sell anything for you.

**Does TraderPilot AI use ChatGPT, an LLM, or any AI model?**
No. There is no language model or generative AI anywhere in this application. "AI" in the name refers to a deterministic, rule-based analysis engine — every number is a computed formula, and every sentence of explanation is assembled from pre-built text tied to an actual computed value. Nothing is ever generated freeform.

**Will TraderPilot AI tell me what will happen to a stock?**
No, and it's built specifically to avoid implying that. It reports what current evidence suggests (e.g., "evidence favors buyers") and explicitly labels its confidence score as *evidence agreement*, never a probability of profit. See [USER_GUIDE.md § Understanding Confidence vs Probability](USER_GUIDE.md#understanding-confidence-vs-probability).

**Is this financial advice?**
No. Nothing in this application constitutes financial advice. It is an educational, decision-support tool for practicing rule-based analysis. Always do your own research and consider consulting a licensed financial advisor before trading with real money.

**Does it cost anything to run?**
No. Market data comes from Yahoo Finance's free, keyless tier via the `yfinance` library. There are no subscriptions, no API keys, and no paid services anywhere in the stack.

**Does my data leave my computer?**
No. The server binds to `127.0.0.1` only and is never reachable from another machine. The only outbound network traffic the application generates is its own requests to Yahoo Finance for market data. There is no telemetry, analytics, or tracking of any kind.

## Data and markets

**Which markets/instruments does it support?**
Primarily NSE (Indian stock exchange) equities, identified by a `.NS` ticker suffix (e.g. `RELIANCE.NS`), plus the NIFTY 50 index (`^NSEI`) and NSE-listed ETFs. The symbol search can technically find global equities, crypto, and other instrument types via Yahoo's search, but the application's own curated defaults (personal watchlist, Scanner Universe) are exclusively NSE instruments, and the rule engine's assumptions (NSE session hours) aren't validated against non-NSE symbols.

**Why doesn't the NIFTY index ever get a BUY or SELL signal?**
Yahoo Finance reports zero traded volume for the index itself (it's not a directly tradable instrument). The rule engine's volume condition needs a genuine reading to evaluate honestly, so the index is shown as market-backdrop context (price, trend, levels) only.

**How current is the price data?**
Delayed roughly 15–20 minutes, per Yahoo Finance's free tier. This is not a real-time or execution-grade data feed, and the application is not designed to be one.

**Why does a scan sometimes fail or come back slowly?**
Large or frequent scans (the default universe is ~164 tickers) can trip Yahoo's free-tier rate limiting. The application surfaces this honestly as a fetch error rather than substituting fake data. See [TROUBLESHOOTING.md § Rate limiting](TROUBLESHOOTING.md#rate-limiting--too-many-requests).

## The verdict and confidence

**What's the difference between WAIT and NO_TRADE?**
WAIT means the rule engine's trigger hasn't fired yet — it's actively watching for a setup. NO_TRADE is a stronger, explicit statement that today's conditions themselves are poor for trading (low trend strength and low relative volume at the same time) — even if something technically triggered, it likely wouldn't be trustworthy.

**Why did a signal fire with only, say, 58% confidence?**
The rule engine's trigger (which fires a real BUY/SELL) and the confluence engine's confidence score (which measures how much broader evidence agrees) are two separate systems. A trade can technically trigger while several other pieces of independent evidence disagree, producing a lower confidence score even though the trigger itself fired cleanly. Read the reasoning panel's "counter-arguments" section to see exactly what's disagreeing.

**Can I change the confidence thresholds or indicator periods?**
Yes, but only by editing [`config.py`](../config.py) directly and restarting the server — these are code-level, not exposed in the Settings UI. Settings (capital, risk %, daily loss limit, etc.) are the user-editable subset; indicator periods and rule thresholds are a separate, developer-facing configuration surface. See [USER_GUIDE.md § Settings](USER_GUIDE.md#settings).

## The scanner

**What's the difference between my watchlist and the Scanner Universe?**
They are separate, non-interchangeable lists. Your personal watchlist ("Default") is what the Dashboard, Market Overview, and Watchlist pages show. The "Scanner Universe" is a separate, larger, curated list (~164 tickers by default) the Market Scanner evaluates. Adding a ticker to one does not add it to the other.

**Does scanning the whole universe log trades to my journal?**
No. The Scanner's analysis path is structurally read-only — it doesn't even accept a database connection, so it cannot write to the journal, no matter how many tickers it scans. Only visiting Trade Analysis for a ticker on your own watchlist can log a real signal.

**Why does one stock rank higher than another with the same verdict?**
Because their confidence scores differ — confidence measures how much of a wide evidence set agrees with the verdict, and two BUY signals can have very different amounts of supporting evidence behind them. See [USER_GUIDE.md § Scanner](USER_GUIDE.md#scanner) for the full scoring formula.

## Risk and the journal

**A signal fired but didn't show up in my Journal — why?**
Check whether your daily loss limit or max open trades limit was already reached at that moment. These two limits are actually enforced: `pipeline.get_ticker_snapshot()` checks both before journaling any new signal, and skips logging it if either is breached — the trigger still fires and is fully explained on-screen, but it's deliberately not added to the Journal, with the specific reason stated. This is the one place a Settings value changes what happens, not just what's displayed.

**Does TraderPilot AI track my actual profit and loss in rupees?**
No. All analytics are expressed in R-multiples (a trade's result relative to what was risked), never currency — there is no share-count or fees/slippage/tax model anywhere in the journal, so a real rupee P&L figure would have to be invented, which the app deliberately never does.

**Can I edit or fake a journal entry?**
No. Signals are exclusively written by the rule engine when its trigger conditions are met. You can attach notes, mistake tags, an emotion tag, and a rating to an existing trade, but you cannot create, edit the core numbers of, or delete a signal through the UI.

**What happens if a single candle's price range touches both my stop and my target?**
The journal conservatively assumes the stop was hit first (plain OHLC data can't determine which happened first within one candle) — a deliberate choice to understate paper performance in the safer direction, rather than assume the better outcome.

**Why can't I set a sector exposure or leverage limit?**
Those settings don't exist, deliberately. TraderPilot has no sector/industry classification for any ticker anywhere in the codebase, and it never models margin or leverage — position sizing is always capped at what your capital can actually afford, no borrowing. Adding a settings field for a limit with nothing real behind it to enforce would be worse than not offering it at all.

## Installation and setup

**Do I need a database server?**
No. Everything is stored in one local SQLite file (`storage/journal.db`), created automatically on first run.

**Do I need Node.js to run the app day-to-day?**
No, only to build the frontend once (`npm run build`). After that, the FastAPI backend serves the static build directly — you can close the terminal you ran `npm` in.

**Can I access TraderPilot AI from my phone or another computer?**
Not by default — the server only binds to `127.0.0.1` on the machine it's running on, by hardcoded design. This is a deliberate security choice, not a missing feature.

For anything not covered here, check [TROUBLESHOOTING.md](TROUBLESHOOTING.md) or the full [USER_GUIDE.md](USER_GUIDE.md).
