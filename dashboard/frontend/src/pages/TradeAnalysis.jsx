// pages/TradeAnalysis.jsx -- the core screen: chart + verdict + trade plan
// + full evidence-based reasoning for one ticker. Every number shown here
// was computed by the backend; this page only arranges it.

import { useEffect, useMemo } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import { msUntilNextClose } from '../lib/marketClock'
import { useMarketStore } from '../state/store'
import ChartPanel from '../charts/ChartPanel'
import Gauge from '../ui/Gauge'
import {
  EmptyState,
  ErrorState,
  FreshnessBadge,
  GlassCard,
  Skeleton,
  SkeletonCard,
  Tag,
  VerdictTag,
} from '../ui/primitives'

const num = (v, digits = 2) => (v == null ? '--' : Number(v).toFixed(digits))

function TickerPicker({ current, onPick }) {
  const watchlist = useQuery('watchlist', api.watchlist, { ttl: 60_000 })
  return (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
      {(watchlist.data?.tickers ?? []).map((w) => (
        <button
          key={w.ticker}
          className="btn"
          style={
            w.ticker === current
              ? { background: 'var(--accent-grad)', color: '#06070c', border: 'none' }
              : undefined
          }
          onClick={() => onPick(w.ticker)}
        >
          {w.ticker.replace('.NS', '')}
        </button>
      ))}
    </div>
  )
}

function IntervalPicker() {
  const interval = useMarketStore((s) => s.interval)
  const setInterval = useMarketStore((s) => s.setInterval)
  return (
    <div style={{ display: 'flex', gap: 4 }}>
      {['5m', '15m', '60m', '1d'].map((iv) => (
        <button
          key={iv}
          className="btn"
          style={{
            padding: '4px 10px',
            fontSize: 12,
            ...(iv === interval ? { borderColor: 'var(--accent-a)', color: 'var(--accent-a)' } : {}),
          }}
          onClick={() => setInterval(iv)}
        >
          {iv}
        </button>
      ))}
    </div>
  )
}

function BlockedBanner({ reason }) {
  if (!reason) return null
  return (
    <GlassCard style={{ borderColor: 'rgba(255,193,77,0.4)' }}>
      <div className="c-wait" style={{ fontWeight: 700, fontSize: 12.5 }}>⚠ Not journaled</div>
      <div className="dim" style={{ fontSize: 12.5, marginTop: 4, lineHeight: 1.6 }}>{reason}</div>
    </GlassCard>
  )
}

function VerdictCard({ analysis }) {
  return (
    <GlassCard style={{ display: 'flex', gap: 18, alignItems: 'center', padding: 20 }}>
      <Gauge value={analysis.confidence} band={analysis.confidence_band} />
      <div style={{ flex: 1, minWidth: 0 }}>
        <VerdictTag verdict={analysis.verdict} size={16} />
        <div className="dim" style={{ fontSize: 12, marginTop: 10, lineHeight: 1.55 }}>
          {analysis.no_trade_reason || analysis.narrative?.headline}
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
          <Tag>trend: {analysis.trend?.replace('_', ' ')}</Tag>
          <Tag tone={analysis.scores.bull >= analysis.scores.bear ? 'buy' : 'sell'}>
            bull {analysis.scores.bull.toFixed(1)} · bear {analysis.scores.bear.toFixed(1)}
          </Tag>
        </div>
      </div>
    </GlassCard>
  )
}

function TradePlanCard({ analysis }) {
  const stops = analysis.stops
  const recommended = stops?.recommended
  return (
    <GlassCard delay={0.05}>
      <div className="label">Trade plan</div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 10 }}>
        <div>
          <div className="faint" style={{ fontSize: 11 }}>Entry (last close)</div>
          <div className="mono" style={{ fontSize: 18, fontWeight: 650 }}>{num(analysis.current_price)}</div>
        </div>
        <div>
          <div className="faint" style={{ fontSize: 11 }}>Recommended stop</div>
          <div className="mono c-sell" style={{ fontSize: 18, fontWeight: 650 }}>
            {num(stops?.recommended_price)}
            {recommended ? <span className="faint" style={{ fontSize: 11 }}> ({recommended})</span> : null}
          </div>
        </div>
      </div>

      <table style={{ width: '100%', marginTop: 12, borderCollapse: 'collapse', fontSize: 12 }}>
        <tbody>
          {analysis.targets?.map((t, i) => (
            <tr key={i} style={{ borderTop: '1px solid var(--border)' }}>
              <td className="faint" style={{ padding: '6px 0' }}>T{i + 1}</td>
              <td className="mono c-buy" style={{ fontWeight: 650 }}>{num(t.price)}</td>
              <td className="mono dim">RR {num(t.rr, 1)}</td>
              <td className="faint" style={{ fontSize: 11 }}>{t.structural ? 'structure' : 'projection'}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {analysis.holding_time ? (
        <div className="dim" style={{ fontSize: 11, marginTop: 10 }}>{analysis.holding_time.note}</div>
      ) : null}

      {analysis.position && !analysis.position.error ? (
        <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--border)' }}>
          <div className="label">Position (from your settings)</div>
          <div className="mono" style={{ fontSize: 13, marginTop: 6 }}>
            {analysis.position.shares} shares · risk {num(analysis.position.risk_amount)} (
            {(analysis.position.risk_pct * 100).toFixed(2)}%)
          </div>
          <div className="faint" style={{ fontSize: 11, marginTop: 4 }}>{analysis.position.note}</div>
        </div>
      ) : null}
    </GlassCard>
  )
}

function Reasoning({ analysis }) {
  const n = analysis.narrative || {}
  const section = (title, items, tone, mark) =>
    items?.length ? (
      <div style={{ marginBottom: 14 }}>
        <div className="label" style={{ marginBottom: 6 }}>{title}</div>
        <ul style={{ margin: 0, padding: 0, listStyle: 'none', display: 'grid', gap: 6 }}>
          {items.map((s, i) => (
            <li key={i} style={{ display: 'flex', gap: 8, fontSize: 12.5, lineHeight: 1.5 }}>
              <span className={`c-${tone}`} style={{ flexShrink: 0 }}>{mark}</span>
              <span className="dim">{s}</span>
            </li>
          ))}
        </ul>
      </div>
    ) : null

  return (
    <GlassCard delay={0.1}>
      <div className="label" style={{ marginBottom: 10 }}>Reasoning — every line cites computed data</div>
      {section('Reasons', n.reasons, 'buy', '✓')}
      {section('Counter-arguments', n.counter_arguments, 'sell', '✗')}
      {section('Invalidations — what would void this plan', analysis.invalidations, 'wait', '⚠')}
      {section('Neutral observations', n.neutral_observations, 'no_trade', '·')}
    </GlassCard>
  )
}

function IndicatorMatrix({ analysis }) {
  const entries = Object.entries(analysis.indicators || {})
  return (
    <GlassCard delay={0.15}>
      <div className="label" style={{ marginBottom: 10 }}>Indicator matrix</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 8 }}>
        {entries.map(([key, { label, value }]) => (
          <div key={key} style={{ padding: '7px 10px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)' }}>
            <div className="faint" style={{ fontSize: 10 }}>{label}</div>
            <div className="mono" style={{ fontSize: 13, fontWeight: 600 }}>
              {value == null ? <span className="faint">warm-up</span> : num(value, Math.abs(value) > 1000 ? 0 : 2)}
            </div>
          </div>
        ))}
      </div>
    </GlassCard>
  )
}

function StructureAndPatterns({ analysis }) {
  const s = analysis.structure || {}
  const events = (s.events || []).slice(-4).reverse()
  const patterns = [...(analysis.chart_patterns || []), ...(analysis.candlestick_patterns || [])]

  return (
    <GlassCard delay={0.2}>
      <div className="label" style={{ marginBottom: 10 }}>Structure & patterns</div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>
        {(s.labels || []).map((l, i) => (
          <Tag key={i} tone={l.startsWith('H') ? 'buy' : 'sell'}>{l}</Tag>
        ))}
      </div>

      {events.length ? (
        <div style={{ display: 'grid', gap: 6, marginBottom: 12 }}>
          {events.map((e, i) => (
            <div key={i} style={{ fontSize: 12 }} className="dim">
              <span className={e.direction === 'bullish' ? 'c-buy' : 'c-sell'} style={{ fontWeight: 700 }}>
                {e.event}
              </span>{' '}
              {e.direction} through <span className="mono">{num(e.level)}</span>{' '}
              <span className="faint">({e.time?.slice(5, 16)})</span>
            </div>
          ))}
        </div>
      ) : null}

      {patterns.length ? (
        <div style={{ display: 'grid', gap: 6 }}>
          {patterns.slice(0, 8).map((p, i) => (
            <div key={i} className="dim" style={{ fontSize: 12 }}>
              <span className={p.direction === 'bullish' ? 'c-buy' : p.direction === 'bearish' ? 'c-sell' : 'c-wait'} style={{ fontWeight: 650 }}>
                {p.pattern.replaceAll('_', ' ')}
              </span>
              {p.detail ? <span className="faint"> — {p.detail}</span> : null}
            </div>
          ))}
        </div>
      ) : (
        <div className="faint" style={{ fontSize: 12 }}>No chart or candlestick patterns detected right now.</div>
      )}
    </GlassCard>
  )
}

function ManagementCard({ analysis }) {
  if (!analysis.management) return null
  return (
    <GlassCard delay={0.25}>
      <div className="label" style={{ marginBottom: 10 }}>In-trade management plan</div>
      <ol style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 8 }}>
        {analysis.management.steps.map((step, i) => (
          <li key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.5 }}>{step}</li>
        ))}
      </ol>
      {analysis.stops?.note ? (
        <div className="faint" style={{ fontSize: 11, marginTop: 10 }}>{analysis.stops.note}</div>
      ) : null}
    </GlassCard>
  )
}

export default function TradeAnalysis() {
  const params = useParams()
  const navigate = useNavigate()
  const selectedTicker = useMarketStore((s) => s.selectedTicker)
  const selectTicker = useMarketStore((s) => s.selectTicker)
  const interval = useMarketStore((s) => s.interval)

  const watchlist = useQuery('watchlist', api.watchlist, { ttl: 60_000 })
  const ticker = params.ticker || selectedTicker || watchlist.data?.tickers?.[0]?.ticker

  useEffect(() => {
    if (params.ticker && params.ticker !== selectedTicker) selectTicker(params.ticker)
  }, [params.ticker, selectedTicker, selectTicker])

  // Every route into this page (Dashboard/Watchlist/MarketOverview links,
  // the global search box) funnels through here -- recording "recently
  // viewed" in this one place covers all of them, not just search.
  useEffect(() => {
    if (ticker) api.markRecentlyViewed(ticker).catch(() => {})
  }, [ticker])

  // Poll cadence derived from the selected timeframe's actual candle-close
  // schedule (lib/marketClock.js) rather than a flat guess -- a 5m chart
  // polls far more often than a 60m one, and nothing polls at all right
  // after a candle just closed. Recomputed only when the interval changes
  // (not on every render/tick): the underlying setInterval period is then
  // a period-based approximation of "roughly once per candle", not a
  // boundary-realigning clock -- exact freshness is still guaranteed
  // server-side by market_data.cache.CandleCache regardless of client
  // poll timing, so this is pacing, not a correctness requirement.
  const refreshMs = useMemo(() => msUntilNextClose(interval), [interval])

  const analysis = useQuery(ticker ? `analysis:${ticker}` : null, () => api.analysis(ticker), {
    ttl: 30_000,
    refreshMs,
  })
  const candles = useQuery(
    ticker ? `candles:${ticker}:${interval}` : null,
    () => api.candles(ticker, { interval, sessions: 2 }),
    { ttl: 30_000, refreshMs },
  )

  if (!ticker) return <SkeletonCard lines={4} />

  const a = analysis.data
  const plan =
    a && !a.error && a.stops?.recommended_price != null
      ? { stop: a.stops.recommended_price, targets: a.targets }
      : null

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>
          {ticker} <span className="faint" style={{ fontSize: 13 }}>trade analysis</span>
        </h1>
        <TickerPicker current={ticker} onPick={(t) => navigate(`/analysis/${encodeURIComponent(t)}`)} />
        <div style={{ flex: 1 }} />
        <IntervalPicker />
        <button className="btn" onClick={() => { analysis.refresh(); candles.refresh() }}>↻ Refresh</button>
        <FreshnessBadge fetchedAt={analysis.fetchedAt} stale={analysis.stale} />
      </div>

      {analysis.error ? <ErrorState error={analysis.error} onRetry={analysis.refresh} /> : null}
      {a?.error ? <EmptyState title={`No analysis for ${ticker}`} hint={a.error} /> : null}
      {a && !a.error ? <BlockedBanner reason={a.journal?.blocked_reason} /> : null}

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.7fr) minmax(300px, 1fr)', gap: 16 }}>
        <GlassCard style={{ padding: 14 }}>
          {candles.data ? (
            <ChartPanel candles={candles.data} openTrade={candles.data.open_trade} plan={interval === '15m' ? plan : null} />
          ) : (
            <Skeleton height={440} />
          )}
          {candles.data?.note ? <div className="faint" style={{ fontSize: 11, marginTop: 8 }}>{candles.data.note}</div> : null}
        </GlassCard>

        <div style={{ display: 'grid', gap: 16, alignContent: 'start' }}>
          {a && !a.error ? <VerdictCard analysis={a} /> : <SkeletonCard lines={3} />}
          {a && !a.error ? <TradePlanCard analysis={a} /> : <SkeletonCard lines={4} />}
        </div>
      </div>

      {a && !a.error ? (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 16 }}>
            <Reasoning analysis={a} />
            <div style={{ display: 'grid', gap: 16, alignContent: 'start' }}>
              <StructureAndPatterns analysis={a} />
              <ManagementCard analysis={a} />
            </div>
          </div>
          <IndicatorMatrix analysis={a} />
          <GlassCard delay={0.3}>
            <div className="label" style={{ marginBottom: 8 }}>Plain-English explanation (rule engine, verbatim)</div>
            <pre className="dim" style={{ whiteSpace: 'pre-wrap', font: '12px/1.6 var(--font-ui)', margin: 0 }}>
              {a.explanation}
            </pre>
          </GlassCard>
        </>
      ) : null}
    </div>
  )
}
