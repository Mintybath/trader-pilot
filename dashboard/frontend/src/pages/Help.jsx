// pages/Help.jsx -- the in-app Help Center: searchable articles grouped by
// category (Getting Started, Platform Tour, Trading Workflow, Indicators,
// Scanner, Risk Management, Journal & Analytics, Troubleshooting, FAQ,
// Glossary), condensed from /docs but kept reachable without leaving the
// app. The "interactive walkthrough" entry point reuses the real
// onboarding flow (Settings.jsx's own replay pattern) rather than
// fabricating a second, separate tutorial.

import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import { GlassCard, Tag } from '../ui/primitives'

// --- Article content -------------------------------------------------------
// Condensed, in-app versions of docs/USER_GUIDE.md's sections. Each article:
// { id, category, title, tags: [search keywords], paragraphs: [...],
//   bullets?: [...], terms?: [[term, def], ...] }

const CATEGORIES = [
  { id: 'getting-started', label: 'Getting Started' },
  { id: 'platform-tour', label: 'Platform Tour' },
  { id: 'trading-workflow', label: 'Trading Workflow' },
  { id: 'indicators', label: 'Every Indicator' },
  { id: 'scanner', label: 'Scanner' },
  { id: 'risk', label: 'Risk Management' },
  { id: 'journal-analytics', label: 'Journal & Analytics' },
  { id: 'troubleshooting', label: 'Troubleshooting' },
  { id: 'faq', label: 'FAQ' },
  { id: 'glossary', label: 'Glossary' },
]

const ARTICLES = [
  // Getting Started
  {
    id: 'what-is-traderpilot',
    category: 'getting-started',
    title: 'What TraderPilot AI is',
    tags: ['about', 'overview', 'ai', 'llm'],
    paragraphs: [
      'TraderPilot AI is a local, deterministic trading-analysis and paper-trading copilot for the Indian stock market (NSE). It fetches free, delayed market data, computes indicators, structure, and pattern detections, applies an explicit rule engine to decide BUY/SELL/WAIT/NO TRADE, logs every real signal to a local journal, and manages the resulting paper trade candle-by-candle.',
      'There is no LLM or generative AI anywhere in this application. "AI" refers to the deterministic analysis pipeline -- every number and every sentence of explanation is produced by auditable code, never invented.',
      'It never places, modifies, or cancels a real trade. Every "trade" is a row in a local database on your own machine -- a paper-trading record, nothing more.',
    ],
  },
  {
    id: 'confidence-vs-probability',
    category: 'getting-started',
    title: 'Confidence vs. Probability',
    tags: ['confidence', 'probability', 'score', 'guarantee'],
    paragraphs: [
      'Confidence (0-100) measures evidence agreement -- of everything the app can compute across 6 evidence families (momentum, trend, volume, volatility, structure, patterns), how much of it points the same direction as the verdict.',
      'It is NEVER a probability of profit. A confidence of 85 means most of the evidence currently agrees -- not "an 85% chance of winning." Nobody, including this app, can know what a stock will actually do next.',
      'Correlated indicators (e.g. RSI, MACD, Stochastic RSI, CCI all agreeing) are capped per evidence family, specifically so several similar momentum readings cannot fake broad, independent agreement.',
    ],
  },
  {
    id: 'verdicts',
    category: 'getting-started',
    title: 'BUY / WAIT / SELL / NO TRADE explained',
    tags: ['buy', 'sell', 'wait', 'no trade', 'verdict'],
    terms: [
      ['BUY', "All four of the rule engine's bullish conditions are true on the current candle -- a real trigger that logs a signal to your Journal."],
      ['SELL', 'The exact mirror of BUY.'],
      ['WAIT', "No trigger fired, but conditions aren't classified as bad -- the engine is watching, nothing to act on yet."],
      ['NO TRADE', 'A stronger statement: the market itself is judged untradeable right now (weak trend AND thin volume at once). Distinct from WAIT -- this is an explicit warning, not just "nothing yet."'],
    ],
  },
  {
    id: 'replay-onboarding',
    category: 'getting-started',
    title: 'Replay the interactive walkthrough',
    tags: ['onboarding', 'tutorial', 'walkthrough', 'interactive'],
    paragraphs: [
      'The 8-step interactive onboarding flow you saw on first launch (ticker selection, timeframes, running an analysis, confidence, stop-loss, risk, trade tracking, journaling) can be replayed at any time.',
    ],
    action: { label: 'Replay onboarding now', to: 'onboarding' },
  },
  {
    id: 'installation-summary',
    category: 'getting-started',
    title: 'Installing and running TraderPilot AI',
    tags: ['install', 'setup', 'port', 'localhost', 'backend', 'frontend'],
    paragraphs: [
      'Backend: create a virtualenv, `pip install -r requirements.txt`, then `python -m server.main` from the project root. This binds to 127.0.0.1:5057 only -- never reachable from another machine.',
      'Frontend: one-time `npm install` + `npm run build` inside dashboard/frontend produces a static build the backend serves directly -- no Node.js process needs to stay running day-to-day.',
      'Database: a single local SQLite file (storage/journal.db), created automatically. No database server to install.',
      'No environment variables or API keys are used anywhere in this application.',
    ],
  },

  // Platform Tour
  {
    id: 'tour-scanner',
    category: 'platform-tour',
    title: 'Market Scanner (landing page)',
    tags: ['scanner', 'home', 'landing'],
    paragraphs: [
      'The application\'s home page. Ranks the ~164-symbol Scanner Universe by evidence quality across three timeframes: Top Intraday, Top Swing, and Top Long-Term Opportunities, plus Most Active, Highest Relative Volume, Recent Breakouts, and Potential Reversals.',
      'Below the curated rows, a filterable full-universe browser lets you switch modes (Intraday/Swing/Long Term) and combine strategy-tag filters (AND logic).',
    ],
  },
  {
    id: 'tour-dashboard',
    category: 'platform-tour',
    title: 'Dashboard',
    tags: ['dashboard'],
    paragraphs: [
      'At-a-glance view of your own personal watchlist: the NIFTY index, a mini signal card per watchlist ticker, any open paper trades, and your account risk-guard status (daily loss, open exposure).',
    ],
  },
  {
    id: 'tour-market',
    category: 'platform-tour',
    title: 'Market Overview',
    tags: ['market overview'],
    paragraphs: [
      'A wider NIFTY chart plus a heat-colored tile grid of your whole watchlist by session change, verdict, and relative volume.',
    ],
  },
  {
    id: 'tour-watchlist',
    category: 'platform-tour',
    title: 'Watchlist',
    tags: ['watchlist', 'add ticker'],
    paragraphs: [
      'Manage your personal "Default" watchlist -- add, remove, and reorder tickers. This is a different, separate list from the Scanner Universe; adding a ticker here does not add it to the Scanner.',
    ],
  },
  {
    id: 'tour-analysis',
    category: 'platform-tour',
    title: 'Trade Analysis',
    tags: ['trade analysis', 'chart', 'indicator matrix'],
    paragraphs: [
      'The core, original per-ticker deep dive -- the only web page (besides the CLI) that can log a real signal to your Journal. Shows the candlestick chart with overlays, the verdict and confidence gauge, the full reasoning panel, the complete indicator matrix, structure and pattern detections, the trade plan, and the in-trade management plan.',
      'The interval picker on this page only changes what the chart displays -- the underlying analysis itself always runs at the core 15-minute interval.',
    ],
  },
  {
    id: 'tour-journal',
    category: 'platform-tour',
    title: 'Journal',
    tags: ['journal', 'trades'],
    paragraphs: [
      'Every real signal (never from the Scanner) is automatically logged here. Review open and closed trades; attach notes, mistake tags, an emotion tag, and a rating to closed trades.',
    ],
  },
  {
    id: 'tour-analytics',
    category: 'platform-tour',
    title: 'Analytics',
    tags: ['analytics', 'stats'],
    paragraphs: [
      'Turns your closed-trade history into win rate, net R, profit factor, an equity curve, an R-distribution histogram, a calendar heatmap, and breakdown tables by ticker/rule condition/mistake tag. All figures are in R-multiples, never currency.',
    ],
  },
  {
    id: 'tour-settings',
    category: 'platform-tour',
    title: 'Settings',
    tags: ['settings', 'capital', 'risk percent'],
    paragraphs: [
      'Configure paper capital, risk % per trade, max daily loss %, max open trades, and refresh cadence -- every number the risk engine depends on. Also where you can replay onboarding.',
    ],
  },

  // Trading Workflow
  {
    id: 'workflow-premarket',
    category: 'trading-workflow',
    title: 'Pre-market preparation',
    tags: ['workflow', 'pre-market', 'morning'],
    paragraphs: [
      'Before the 09:15 IST session opens, review the Market Scanner\'s Top Intraday/Swing sections and check the Dashboard\'s risk-guard card to confirm your account state is clean before the day starts.',
    ],
  },
  {
    id: 'workflow-during',
    category: 'trading-workflow',
    title: 'During and after a trade',
    tags: ['workflow', 'trade management', 'exit'],
    paragraphs: [
      'Once a signal is logged, the automated trade manager evaluates it on every new candle -- moving the stop to breakeven and scaling out automatically, without you doing anything. The trade closes automatically when a candle touches its stop or target.',
      'After close: open the trade in the Journal, write a note, tag any mistakes honestly, record your emotion and whether you followed the plan, and rate it 1-5.',
    ],
  },
  {
    id: 'workflow-review',
    category: 'trading-workflow',
    title: 'Weekly and monthly review',
    tags: ['workflow', 'review', 'weekly', 'monthly'],
    paragraphs: [
      'Weekly: open Analytics and check the calendar heatmap, the equity curve\'s slope, and especially the "by mistake tag" table -- it shows exactly how much your own undisciplined behavior is costing you in R.',
      'Monthly: once you have 20+ closed trades, the Sharpe ratio (per trade, not annualized) becomes available. Cross-reference the "by ticker" and "by rule condition" tables for concentration patterns.',
    ],
  },

  // Indicators (condensed; full detail in docs/USER_GUIDE.md)
  {
    id: 'ind-rsi-macd',
    category: 'indicators',
    title: 'RSI & MACD',
    tags: ['rsi', 'macd', 'momentum'],
    terms: [
      ['RSI', "0-100 scale of how aggressively a stock was bought/sold recently. The rule engine's trigger needs a FRESH cross of 55/45, not just a high/low reading."],
      ['MACD', 'A fast EMA vs. a slower one, plus a signal line. The MACD line crossing its signal line is a direct rule-engine input.'],
    ],
  },
  {
    id: 'ind-vwap-volume',
    category: 'indicators',
    title: 'VWAP & Volume',
    tags: ['vwap', 'volume', 'volume ratio', 'rvol'],
    terms: [
      ['VWAP', "Today's volume-weighted average price, resets each session. Intraday-only -- unstable early in the session."],
      ['Volume ratio', "Current candle's volume vs. its 20-candle average; must exceed 1.2x for the rule engine's trigger."],
      ['Relative Volume (RVOL)', 'Time-of-day-aware volume comparison; below 0.8x alongside weak trend can trigger a NO TRADE verdict.'],
    ],
  },
  {
    id: 'ind-trend',
    category: 'indicators',
    title: 'Trend indicators (EMA, ADX, Supertrend, PSAR, Ichimoku)',
    tags: ['ema', 'adx', 'supertrend', 'psar', 'ichimoku', 'trend'],
    paragraphs: [
      'EMA20/EMA50 crosses and stacking, ADX trend strength (below 20 = potential chop), Supertrend and Parabolic SAR (trailing trend lines), and the Ichimoku Cloud (regime classification) all contribute weighted evidence to the "trend" family in the confidence score.',
    ],
  },
  {
    id: 'ind-volatility-structure',
    category: 'indicators',
    title: 'Volatility & structure (ATR, Bollinger, S/R, patterns)',
    tags: ['atr', 'bollinger', 'support', 'resistance', 'patterns', 'candlestick'],
    paragraphs: [
      'ATR is the yardstick behind every stop-loss and holding-time calculation. Bollinger Bands/%B flag stretched or squeezed conditions. Support/resistance come from confirmed swing highs/lows, never round numbers. 9 candlestick patterns and 11 chart patterns are detected geometrically from that same swing structure.',
    ],
  },

  // Scanner
  {
    id: 'scanner-scoring',
    category: 'scanner',
    title: 'How scanner scores are calculated',
    tags: ['score', 'ranking', 'opportunity score'],
    paragraphs: [
      'BUY/SELL verdicts score = confidence, directly. WAIT verdicts are capped at min(45, confidence x 0.5) -- strong agreement that nothing is happening is not an opportunity. NO TRADE always scores 0.',
      'Bands: 85+ Very Strong Setup, 75+ Strong Setup, 60+ Watchlist Candidate, 50+ Neutral, below 50 Avoid.',
    ],
  },
  {
    id: 'scanner-regime',
    category: 'scanner',
    title: 'Market Regime Detection',
    tags: ['regime', 'vix', 'nifty', 'banknifty', 'trend day', 'volatility', 'universe breadth'],
    paragraphs: [
      "Before ranking any stock, the banner at the top of the Market Scanner reads the broader market: NIFTY and BANKNIFTY's own trend, India VIX, and universe breadth (the % of the scanned universe trending up minus down -- our own honest approximation of advance/decline breadth, since real NSE-wide breadth has no free data source).",
      'Three independent reads come out of this: a direction label (Strong/Weak Bull/Bear Trend, or Range Bound), a volatility label (High/Normal/Low), and a day-type label (Trend Day / Mean Reversion Day / Undetermined). A day can honestly be several at once.',
      "This same read also feeds every individual stock's confidence score as a market_context evidence family -- when a stock's own trend agrees with the broader regime, that counts as extra, capped evidence.",
    ],
  },
  {
    id: 'scanner-filters',
    category: 'scanner',
    title: 'Strategy tags and filters',
    tags: ['filters', 'tags', 'momentum', 'breakout', 'low risk'],
    paragraphs: [
      '14 boolean tags -- Momentum, Breakout, Reversal, Pullback, Trend Following, Mean Reversion, Low Risk, High Volume, Large/Mid/Small Cap, ETF, Index, Crypto -- each derived from already-computed values. Selecting multiple filters requires a result to match ALL of them (AND logic).',
    ],
  },
  {
    id: 'scanner-universe-vs-watchlist',
    category: 'scanner',
    title: 'Scanner Universe vs. your Watchlist',
    tags: ['universe', 'watchlist', 'difference'],
    paragraphs: [
      'These are two separate, non-interchangeable lists. Your personal watchlist ("Default") is what Dashboard/Market Overview/Watchlist show. The Scanner Universe (~164 tickers by default) is what the Market Scanner evaluates. Adding a ticker to one does not affect the other.',
      'Scanning -- even the entire universe, repeatedly -- never writes anything to your Journal. Only Trade Analysis (or the CLI) can log a real signal.',
    ],
  },

  // Risk Management
  {
    id: 'risk-position-sizing',
    category: 'risk',
    title: 'Position sizing & risk per trade',
    tags: ['position size', 'risk percent', 'capital'],
    paragraphs: [
      'shares = min(floor(risk_budget / stop_distance), floor(capital / entry_price)), where risk_budget = capital x risk_pct_per_trade. If this comes out to 0, the app says so explicitly instead of rounding up.',
      'Risk % per trade is set in Settings (0.1%-5%, default 1%) -- the fraction of capital you accept losing if a trade\'s stop is hit.',
    ],
  },
  {
    id: 'risk-stops-targets',
    category: 'risk',
    title: 'Stop-loss, targets, and risk-reward',
    tags: ['stop loss', 'target', 'risk reward'],
    paragraphs: [
      'Four stop candidates are computed (ATR, swing, support/resistance, EMA); the tightest one that still clears a volatility-based noise floor is recommended, with its exact basis named.',
      'Up to three targets are drawn from real support/resistance structure; risk-reward is shown per target.',
    ],
  },
  {
    id: 'risk-management-inflight',
    category: 'risk',
    title: 'Breakeven, scaling out, and invalidation',
    tags: ['breakeven', 'scale out', 'trailing stop', 'invalidation'],
    paragraphs: [
      'Once a trade moves 1R in its favor, the live stop automatically moves to entry (breakeven) -- fully automated, no action needed from you. Once price covers 50% of the distance to target, 50% of the position is marked scaled out.',
      'Invalidation conditions are concrete, checkable statements (e.g. a close through the slow EMA) describing when the original idea no longer holds, distinct from the stop price itself.',
    ],
  },

  // Journal & Analytics
  {
    id: 'journal-fields',
    category: 'journal-analytics',
    title: 'Journal fields, mistake tags, and emotions',
    tags: ['journal', 'mistake tag', 'emotion', 'note'],
    paragraphs: [
      'Every real signal is machine-logged with entry/stop/target, which rule conditions fired, and the saved explanation. You can attach a free-text note, mistake tags, an emotion tag, a followed-plan flag, and a 1-5 rating to any closed trade.',
    ],
    bullets: [
      'Mistake tags: chased_entry, ignored_stop, moved_stop_wider, oversized, counter_trend, no_plan, exited_early, revenge_trade, boredom_trade, ignored_no_trade',
      'Emotion tags: calm, confident, anxious, fomo, frustrated, bored',
    ],
  },
  {
    id: 'analytics-metrics',
    category: 'journal-analytics',
    title: 'Analytics metrics and how to improve',
    tags: ['win rate', 'expectancy', 'equity curve', 'sharpe'],
    paragraphs: [
      'All figures are in R-multiples, never currency. Win rate, net R, profit factor, expectancy (average R), max drawdown, and Sharpe (once 20+ trades exist) are the headline stats; the equity curve, R-distribution histogram, and calendar heatmap visualize them over time.',
      'To improve: start with the "by mistake tag" breakdown -- if one tag dominates your losing R, that is the single highest-leverage behavior to fix.',
    ],
  },

  // Troubleshooting
  {
    id: 'trouble-rate-limit',
    category: 'troubleshooting',
    title: 'Rate limiting / "Too Many Requests"',
    tags: ['rate limit', 'too many requests', 'fetch failed'],
    paragraphs: [
      "Yahoo Finance's free tier applies rate limiting under heavy usage -- an external, temporary condition, not a bug. Wait a few minutes and retry; avoid very large or very frequent full-universe scans in a short window.",
    ],
  },
  {
    id: 'trouble-server',
    category: 'troubleshooting',
    title: 'Server won\'t start / port in use',
    tags: ['port', '5057', 'module not found', 'startup'],
    paragraphs: [
      'Run `python -m server.main` from the project root with your virtualenv activated. If port 5057 is already in use, another instance may already be running -- find and stop it (`lsof -i :5057` then `kill <PID>` on macOS/Linux).',
    ],
  },
  {
    id: 'trouble-frontend-not-built',
    category: 'troubleshooting',
    title: '"Frontend not built yet" message',
    tags: ['frontend not built', 'npm run build'],
    paragraphs: [
      'Run `npm run build` inside dashboard/frontend, then restart the backend. The backend serves the static build from dashboard/frontend/dist -- it must exist first.',
    ],
  },
  {
    id: 'trouble-no-signal',
    category: 'troubleshooting',
    title: 'A signal I expected didn\'t appear in the Journal',
    tags: ['no signal', 'journal empty', 'missing trade'],
    paragraphs: [
      'Only Trade Analysis (or the CLI) can write a signal, and only when all four rule-engine conditions are true simultaneously. Scanning the Market Scanner never writes signals, even for tickers on your own watchlist.',
    ],
  },

  // FAQ
  {
    id: 'faq-broker',
    category: 'faq',
    title: 'Does TraderPilot AI place real trades?',
    tags: ['broker', 'real money', 'execution'],
    paragraphs: ['No. There is no broker integration anywhere. Every "trade" is a local database row -- a paper-trading record only.'],
  },
  {
    id: 'faq-cost',
    category: 'faq',
    title: 'Does it cost anything to run?',
    tags: ['cost', 'free', 'subscription'],
    paragraphs: ['No. Market data is free via Yahoo Finance. No subscriptions, API keys, or paid services anywhere in the stack.'],
  },
  {
    id: 'faq-data-privacy',
    category: 'faq',
    title: 'Does my data leave my computer?',
    tags: ['privacy', 'telemetry', 'localhost'],
    paragraphs: ['No. The server binds to 127.0.0.1 only. The only outbound traffic is the app\'s own requests to Yahoo Finance for market data. No telemetry or tracking of any kind.'],
  },
  {
    id: 'faq-index-signal',
    category: 'faq',
    title: 'Why does NIFTY never get a BUY/SELL signal?',
    tags: ['nifty', 'index', 'no signal'],
    paragraphs: ["Yahoo Finance reports zero traded volume for the index itself. The rule engine's volume condition needs a genuine reading, so the index is shown as market backdrop only."],
  },

  // Glossary (kept as a dedicated searchable category, matching docs/GLOSSARY.md)
  {
    id: 'glossary-core',
    category: 'glossary',
    title: 'Core terms',
    tags: ['glossary', 'terms', 'definitions'],
    terms: [
      ['R / R-multiple', "A trade's result relative to what was risked. Risked 5 points, up 5? That's +1R. All analytics here are in R."],
      ['Support / resistance', 'Prices where confirmed swing lows/highs formed before -- a reaction is more likely there than at a random price.'],
      ['Break of structure', "A close beyond the latest swing extreme in the trend's direction -- continuation evidence."],
      ['Change of character', 'The first close through the swing that protected the trend -- the earliest objective reversal warning.'],
      ['Fair value gap', 'A 3-candle imbalance where price skipped a band entirely; often revisited ("filled") later.'],
      ['Order block', 'The last opposite candle before an impulsive move -- a rule-based marker of where large interest was filled.'],
      ['Evidence family', 'One of 6 groups (momentum, trend, volume, volatility, structure, patterns) that confidence scoring caps individually, so correlated indicators cannot stack.'],
      ['Paper trade', 'A simulated trade recorded only in the local database -- no real money or broker order is ever involved.'],
    ],
  },
]

function highlightMatch(text, query) {
  if (!query) return text
  const idx = text.toLowerCase().indexOf(query.toLowerCase())
  if (idx === -1) return text
  return (
    <>
      {text.slice(0, idx)}
      <mark style={{ background: 'var(--accent-grad)', color: '#06070c', borderRadius: 3, padding: '0 2px' }}>
        {text.slice(idx, idx + query.length)}
      </mark>
      {text.slice(idx + query.length)}
    </>
  )
}

function matches(article, query) {
  if (!query) return true
  const q = query.toLowerCase()
  if (article.title.toLowerCase().includes(q)) return true
  if (article.tags?.some((t) => t.toLowerCase().includes(q))) return true
  if (article.paragraphs?.some((p) => p.toLowerCase().includes(q))) return true
  if (article.bullets?.some((b) => b.toLowerCase().includes(q))) return true
  if (article.terms?.some(([term, def]) => term.toLowerCase().includes(q) || def.toLowerCase().includes(q))) return true
  return false
}

function ArticleCard({ article, query, navigate, replayOnboarding }) {
  const categoryLabel = CATEGORIES.find((c) => c.id === article.category)?.label
  return (
    <GlassCard style={{ display: 'grid', gap: 10 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <div style={{ fontWeight: 700, fontSize: 14 }}>{highlightMatch(article.title, query)}</div>
        <Tag>{categoryLabel}</Tag>
      </div>
      {article.paragraphs?.map((p, i) => (
        <div key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.7 }}>
          {highlightMatch(p, query)}
        </div>
      ))}
      {article.bullets ? (
        <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 6 }}>
          {article.bullets.map((b, i) => (
            <li key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>
              {highlightMatch(b, query)}
            </li>
          ))}
        </ul>
      ) : null}
      {article.terms ? (
        <div style={{ display: 'grid', gap: 8 }}>
          {article.terms.map(([term, def]) => (
            <div key={term} style={{ display: 'grid', gridTemplateColumns: '150px 1fr', gap: 12 }}>
              <div className="mono" style={{ fontWeight: 700, fontSize: 12 }}>{highlightMatch(term, query)}</div>
              <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>{highlightMatch(def, query)}</div>
            </div>
          ))}
        </div>
      ) : null}
      {article.action ? (
        <button className="btn" style={{ justifySelf: 'start' }} onClick={replayOnboarding}>
          {article.action.label}
        </button>
      ) : null}
    </GlassCard>
  )
}

const LIMITS = [
  'Market data is free and delayed ~15-20 minutes (yfinance). This is a learning tool, not an execution terminal.',
  "yfinance caps intraday history (~60 days of 15m candles); the engine works inside those caps and says so when it can't.",
  "The NIFTY index has no traded volume in Yahoo's data, so it never gets BUY/SELL signals — backdrop only.",
  'When one candle spans both stop and target, the journal conservatively assumes the stop hit first.',
  'Paper trades have no fees, slippage, or taxes. Analytics are in R, never rupees — there are no share counts.',
  "No WebSockets on purpose: with delayed data and a 60s server cache, polling gently is strictly simpler and equally fresh.",
]

export default function Help() {
  const navigate = useNavigate()
  const config = useQuery('config', api.config, { ttl: 600_000 })
  const [query, setQuery] = useState('')
  const [activeCategory, setActiveCategory] = useState(null)

  const replayOnboarding = async () => {
    await api.updateSettings({ onboarding_complete: false })
    localStorage.removeItem('tp_onboarded')
    navigate('/onboarding')
  }

  const filtered = useMemo(() => {
    return ARTICLES.filter((a) => matches(a, query)).filter((a) => (query ? true : !activeCategory || a.category === activeCategory))
  }, [query, activeCategory])

  const counts = useMemo(() => {
    const c = {}
    for (const cat of CATEGORIES) c[cat.id] = ARTICLES.filter((a) => a.category === cat.id).length
    return c
  }, [])

  return (
    <div style={{ display: 'grid', gap: 16, maxWidth: 1040 }}>
      <div>
        <h1 style={{ margin: 0, fontSize: 20 }}>Help & Documentation</h1>
        <div className="faint" style={{ fontSize: 12, marginTop: 4 }}>
          Search or browse everything about how TraderPilot AI works, without leaving the app.
        </div>
      </div>

      <GlassCard>
        <div className="dim" style={{ fontSize: 13, lineHeight: 1.7 }}>
          TraderPilot AI computes indicators, market structure, and patterns locally, runs a small explicit rule engine
          (BUY / SELL / WAIT — plus NO TRADE when the market itself is untradeable), and explains every conclusion from
          the actual numbers. It logs paper trades to a local SQLite journal and manages them candle-by-candle so you
          can practice discipline before risking anything. <b>It never executes trades and never predicts profits.</b>
        </div>
        {config.data ? (
          <div className="faint" style={{ fontSize: 11, marginTop: 10 }}>{config.data.disclaimer}</div>
        ) : null}
      </GlassCard>

      <GlassCard style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <div style={{ flex: 1, minWidth: 240 }}>
          <div style={{ fontWeight: 700, fontSize: 14 }}>New to TraderPilot? Start with the Interactive User Guide</div>
          <div className="dim" style={{ fontSize: 12.5, marginTop: 4, lineHeight: 1.6 }}>
            A complete, beginner-friendly walkthrough of every page, every indicator, every workflow, and every term —
            with a searchable glossary, FAQ, and troubleshooting, all in one place.
          </div>
        </div>
        <a className="btn primary" href="/guide.html" target="_blank" rel="noopener" style={{ textDecoration: 'none' }}>
          Open Interactive Guide →
        </a>
      </GlassCard>

      <input
        className="input"
        placeholder='Search help articles (e.g. "stop loss", "confidence", "rate limit")...'
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        style={{ fontSize: 13, padding: '10px 14px' }}
      />

      <div style={{ display: 'grid', gridTemplateColumns: '190px 1fr', gap: 16, alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 4, position: 'sticky', top: 8 }}>
          <button
            className="btn"
            style={{
              justifyContent: 'flex-start',
              background: !activeCategory && !query ? 'rgba(255,255,255,0.08)' : 'transparent',
              border: '1px solid var(--border)',
            }}
            onClick={() => {
              setActiveCategory(null)
              setQuery('')
            }}
          >
            All articles
          </button>
          {CATEGORIES.map((cat) => (
            <button
              key={cat.id}
              className="btn"
              style={{
                justifyContent: 'flex-start',
                fontSize: 12,
                background: activeCategory === cat.id && !query ? 'rgba(255,255,255,0.08)' : 'transparent',
                border: '1px solid var(--border)',
              }}
              onClick={() => {
                setActiveCategory(cat.id)
                setQuery('')
              }}
            >
              {cat.label} <span className="faint">({counts[cat.id]})</span>
            </button>
          ))}
        </div>

        <div style={{ display: 'grid', gap: 12 }}>
          {query ? (
            <div className="faint" style={{ fontSize: 11 }}>
              {filtered.length} result{filtered.length === 1 ? '' : 's'} for "{query}"
            </div>
          ) : null}
          {filtered.length === 0 ? (
            <GlassCard>
              <div className="dim" style={{ fontSize: 13 }}>No articles match "{query}". Try a different term.</div>
            </GlassCard>
          ) : (
            filtered.map((a) => (
              <ArticleCard key={a.id} article={a} query={query} navigate={navigate} replayOnboarding={replayOnboarding} />
            ))
          )}
        </div>
      </div>

      <GlassCard>
        <div className="label" style={{ marginBottom: 10 }}>Known limitations — read these</div>
        <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 8 }}>
          {LIMITS.map((l, i) => (
            <li key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>{l}</li>
          ))}
        </ul>
      </GlassCard>

      <div className="faint" style={{ fontSize: 11, textAlign: 'center', paddingBottom: 8 }}>
        The complete written manual (including the full API reference and architecture guide) lives in this project's
        <code className="mono" style={{ margin: '0 4px' }}>/docs</code> directory.
      </div>
    </div>
  )
}
