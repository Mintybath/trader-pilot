# TraderPilot AI — Documentation

TraderPilot AI is a local-first, deterministic (no AI model, no LLM) trading analysis and paper-trading copilot for the Indian stock market (NSE). It runs entirely on your own machine — a FastAPI backend plus a React single-page app — with free, delayed market data, a local SQLite journal, and zero cloud dependency.

This `/docs` directory is the complete first-party manual. Every document here was written by inspecting the actual source code (`config.py`, `signals/`, `analysis/`, `risk/`, `scanner/`, `server/routers/`, the React frontend, and the test suite) — nothing described here is aspirational or planned; if it's documented, it exists in the code today.

## Where to start

| If you want to... | Read this |
|---|---|
| Get the app running in the next 5 minutes | [QUICK_START.md](QUICK_START.md) |
| Understand the whole platform in depth, page by page | [USER_GUIDE.md](USER_GUIDE.md) |
| See one full trade from scan to journal review | [FIRST_TRADE_WALKTHROUGH.md](FIRST_TRADE_WALKTHROUGH.md) |
| Look up exactly what a specific feature does | [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md) |
| Call the backend directly (scripts, integrations) | [API_REFERENCE.md](API_REFERENCE.md) |
| Fix something that isn't working | [TROUBLESHOOTING.md](TROUBLESHOOTING.md) |
| Get a quick answer to a common question | [FAQ.md](FAQ.md) |
| Look up a trading or app-specific term | [GLOSSARY.md](GLOSSARY.md) |
| Understand how the system is built internally | [ARCHITECTURE.md](ARCHITECTURE.md) |
| See what changed and when | [CHANGELOG.md](CHANGELOG.md) |

## Document map

- **[README.md](README.md)** *(this file)* — index and orientation.
- **[QUICK_START.md](QUICK_START.md)** — the fastest path from `git clone` to a running app.
- **[USER_GUIDE.md](USER_GUIDE.md)** — the comprehensive manual: installation, first launch, every page, every feature, the full trading workflow, every indicator, risk management, the journal, analytics, a beginner's guide, a complete worked example, keyboard shortcuts, and troubleshooting, all in one place.
- **[FIRST_TRADE_WALKTHROUGH.md](FIRST_TRADE_WALKTHROUGH.md)** — a focused, standalone walkthrough of one hypothetical trade from the Scanner through to the Journal and Analytics.
- **[FEATURE_REFERENCE.md](FEATURE_REFERENCE.md)** — a catalog of every implemented feature with purpose, internal mechanics, inputs, outputs, limitations, and an example.
- **[API_REFERENCE.md](API_REFERENCE.md)** — the full local REST API surface (`/api/v1/*` and the legacy `/api/*` routes), request/response shapes, and error format.
- **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** — symptoms, causes, and fixes for installation and runtime problems.
- **[FAQ.md](FAQ.md)** — short answers to the questions users ask most.
- **[GLOSSARY.md](GLOSSARY.md)** — every trading term and app-specific term used anywhere in the product.
- **[ARCHITECTURE.md](ARCHITECTURE.md)** — the technical design: frontend, backend, database, market-data layer, trading engine, risk engine, journal, caching, and folder structure.
- **[CHANGELOG.md](CHANGELOG.md)** — the project's build history, grouped by release phase.

## In the application itself

The same material is also available without leaving the app: open the **Help** page from the sidebar (or press it directly at `#/help`) for a searchable in-app Help Center covering Getting Started, the Platform Tour, Trading Workflow, Indicators, Risk Management, Journal & Analytics, Troubleshooting, FAQ, and the Glossary.

## Three things to know before reading further

1. **TraderPilot AI never executes trades.** There is no broker integration anywhere in the codebase. Every "trade" is a row in a local SQLite database — a paper-trading record, nothing more.
2. **There is no LLM or generative AI anywhere in this application.** Every number and every sentence of explanation is produced by deterministic, auditable code — indicator math, rule evaluation, and template-filling over already-computed values. "AI" in the product name refers to the deterministic analysis pipeline, not a language model.
3. **Confidence is not a probability of profit.** Wherever you see a confidence score or an opportunity score, it measures how much of the computed evidence agrees with a verdict — never a prediction of what will happen next. See [USER_GUIDE.md § Understanding Confidence vs Probability](USER_GUIDE.md#understanding-confidence-vs-probability) for the full explanation.
