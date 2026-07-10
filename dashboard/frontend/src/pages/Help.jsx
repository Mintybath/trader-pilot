// pages/Help.jsx -- glossary (the same vocabulary signals/explain.py
// teaches), how the engine works, limitations, and the standing disclaimer.

import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import { GlassCard } from '../ui/primitives'

const GLOSSARY = [
  ['RSI', '0-100 scale of how aggressively a stock was bought or sold recently. Above ~70 traditionally overbought, below ~30 oversold.'],
  ['VWAP', "Today's average traded price weighted by volume; resets each session. Price above it = today's buyers are in control."],
  ['MACD', 'A fast EMA of price vs a slower one. The MACD line crossing above its signal line = strengthening short-term momentum.'],
  ['EMA / SMA', 'Averages of recent closes; the EMA weights recent candles more. The EMA20/EMA50 pair is the classic trend gauge.'],
  ['ATR', 'Average True Range — how much this stock typically moves per candle. The yardstick behind stops and holding-time estimates.'],
  ['ADX', 'Trend strength, 0-100, direction-agnostic. Below ~20 = chop; the engine can call NO TRADE in dead chop.'],
  ['R / R-multiple', 'A trade\'s progress relative to what was risked. Risked 5 points and up 5? That\'s +1R. All analytics here are in R.'],
  ['Support / resistance', 'Prices where confirmed swing lows/highs formed before — where a reaction is more likely than at a random price.'],
  ['Break of structure', 'A close beyond the latest swing extreme in the trend\'s direction — continuation evidence.'],
  ['Change of character', 'The first close through the swing that protected the trend — the earliest objective reversal warning.'],
  ['Fair value gap', 'A 3-candle imbalance where price skipped a band entirely; often revisited ("filled") later.'],
  ['Order block', 'The last opposite candle before an impulsive move — a rule-based marker of where large interest was filled.'],
  ['Confidence', 'How much of the computed evidence agrees with the verdict, families capped so correlated indicators can\'t stack. NEVER a probability of profit.'],
]

const LIMITS = [
  'Market data is free and delayed ~15-20 minutes (yfinance). This is a learning tool, not an execution terminal.',
  'yfinance caps intraday history (~60 days of 15m candles); the engine works inside those caps and says so when it can\'t.',
  'The NIFTY index has no traded volume in Yahoo\'s data, so it never gets BUY/SELL signals — backdrop only.',
  'When one candle spans both stop and target, the journal conservatively assumes the stop hit first.',
  'Paper trades have no fees, slippage, or taxes. Analytics are in R, never rupees — there are no share counts.',
  'No WebSockets on purpose: with delayed data and a 60s server cache, polling gently is strictly simpler and equally fresh.',
]

export default function Help() {
  const config = useQuery('config', api.config, { ttl: 600_000 })

  return (
    <div style={{ display: 'grid', gap: 16, maxWidth: 860 }}>
      <h1 style={{ margin: 0, fontSize: 20 }}>Help</h1>

      <GlassCard>
        <div className="label" style={{ marginBottom: 8 }}>What this is</div>
        <div className="dim" style={{ fontSize: 13, lineHeight: 1.7 }}>
          TraderPilot AI computes indicators, market structure, and patterns locally, runs a small explicit rule
          engine (BUY / SELL / WAIT — plus NO TRADE when the market itself is untradeable), and explains every
          conclusion from the actual numbers. It logs paper trades to a local SQLite journal and manages them
          candle-by-candle (breakeven moves, scale-outs) so you can practice discipline before risking anything.
          <b> It never executes trades and never predicts profits.</b>
        </div>
        {config.data ? (
          <div className="faint" style={{ fontSize: 11, marginTop: 10 }}>{config.data.disclaimer}</div>
        ) : null}
      </GlassCard>

      <GlassCard>
        <div className="label" style={{ marginBottom: 10 }}>Glossary</div>
        <div style={{ display: 'grid', gap: 10 }}>
          {GLOSSARY.map(([term, text]) => (
            <div key={term} style={{ display: 'grid', gridTemplateColumns: '150px 1fr', gap: 12 }}>
              <div className="mono" style={{ fontWeight: 700, fontSize: 12 }}>{term}</div>
              <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>{text}</div>
            </div>
          ))}
        </div>
      </GlassCard>

      <GlassCard>
        <div className="label" style={{ marginBottom: 10 }}>Known limitations — read these</div>
        <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 8 }}>
          {LIMITS.map((l, i) => (
            <li key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>{l}</li>
          ))}
        </ul>
      </GlassCard>
    </div>
  )
}
