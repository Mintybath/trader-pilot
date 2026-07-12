// pages/ScannerDetail.jsx -- full detail behind an opportunity card click.
// Intraday/swing share the exact analysis shape TradeAnalysis.jsx already
// renders (server/serializers.serialize_analysis), plus the scanner's
// score/tags and beginner layer on top. Long-term is a different kind of
// claim (a thesis, not a trade plan) and gets its own layout.

import { useMemo } from 'react'
import { useParams, useSearchParams, Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import ChartPanel from '../charts/ChartPanel'
import Gauge from '../ui/Gauge'
import { EmptyState, ErrorState, FreshnessBadge, GlassCard, Skeleton, SkeletonCard, Tag, VerdictTag } from '../ui/primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))

const STAR_COLOR = { Elite: 'var(--buy)', Excellent: 'var(--buy)', Good: 'var(--wait)', Weak: 'var(--no-trade)', Ignore: 'var(--sell)' }
const GATE_LABELS = {
  trend_agrees: 'Trend agrees with the verdict',
  volume_agrees: 'Volume confirms the verdict',
  regime_agrees: "Today's market regime agrees",
  risk_reward_acceptable: 'Risk-reward clears the bar',
  no_nearby_opposing_level: 'No opposing level too close to entry',
  no_major_warning_signal: 'No single strong counter-argument',
}

function StarRow({ stars = 1, label }) {
  const color = STAR_COLOR[label] || 'var(--no-trade)'
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <span className="mono" style={{ fontSize: 18, letterSpacing: 2 }}>
        <span style={{ color }}>{'★'.repeat(stars)}</span>
        <span style={{ color: 'var(--text-faint)' }}>{'★'.repeat(5 - stars)}</span>
      </span>
      <span className="mono" style={{ fontSize: 13, fontWeight: 700, color }}>{label}</span>
    </div>
  )
}
const MODES = [
  { value: 'intraday', label: 'Intraday' },
  { value: 'swing', label: 'Swing' },
  { value: 'long_term', label: 'Long Term' },
]

function ModeSwitch({ ticker, mode }) {
  return (
    <div style={{ display: 'flex', gap: 4 }}>
      {MODES.map((m) => (
        <Link
          key={m.value}
          to={`/scanner/${encodeURIComponent(ticker)}?mode=${m.value}`}
          className="btn"
          style={{
            padding: '5px 12px',
            fontSize: 11,
            textDecoration: 'none',
            ...(mode === m.value ? { borderColor: 'var(--accent-a)', color: 'var(--accent-a)' } : {}),
          }}
        >
          {m.label}
        </Link>
      ))}
    </div>
  )
}

function SentenceList({ title, items, tone, mark }) {
  if (!items?.length) return null
  return (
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
  )
}

function IntradaySwingDetail({ ticker, mode, payload }) {
  const a = payload.detail
  const scan = payload.scan
  const beginner = payload.beginner
  const interval = mode === 'swing' ? '1d' : '15m'
  const candles = useQuery(`scanner-candles:${ticker}:${interval}`, () => api.candles(ticker, { interval, sessions: mode === 'swing' ? 1 : 2 }), {
    ttl: 45_000,
  })

  if (a.error) return <EmptyState title={`No ${mode} analysis for ${ticker}`} hint={a.error} />

  const plan = a.stops?.recommended_price != null ? { stop: a.stops.recommended_price, targets: a.targets } : null

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.7fr) minmax(300px, 1fr)', gap: 16 }}>
        <GlassCard style={{ padding: 14 }}>
          {candles.data ? <ChartPanel candles={candles.data} openTrade={candles.data.open_trade} plan={plan} /> : <Skeleton height={440} />}
        </GlassCard>

        <div style={{ display: 'grid', gap: 16, alignContent: 'start' }}>
          <GlassCard style={{ display: 'flex', gap: 18, alignItems: 'center', padding: 20 }}>
            <Gauge value={scan.confidence} band={a.confidence_band} />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span className="mono" style={{ fontSize: 22, fontWeight: 800 }}>{scan.score}</span>
                <VerdictTag verdict={scan.verdict} size={14} />
              </div>
              <div className="dim" style={{ fontSize: 11, marginTop: 6 }}>{scan.label} · {a.confidence_note}</div>
            </div>
          </GlassCard>

          <GlassCard>
            <div className="label" style={{ marginBottom: 10 }}>Trade plan</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <div>
                <div className="faint" style={{ fontSize: 11 }}>Entry</div>
                <div className="mono" style={{ fontSize: 16, fontWeight: 650 }}>{num(scan.entry)}</div>
              </div>
              <div>
                <div className="faint" style={{ fontSize: 11 }}>Stop ({scan.stop_basis || '--'})</div>
                <div className="mono c-sell" style={{ fontSize: 16, fontWeight: 650 }}>{num(scan.stop)}</div>
              </div>
            </div>
            {scan.targets?.length ? (
              <table style={{ width: '100%', marginTop: 10, borderCollapse: 'collapse', fontSize: 12 }}>
                <tbody>
                  {scan.targets.map((t, i) => (
                    <tr key={i} style={{ borderTop: '1px solid var(--border)' }}>
                      <td className="faint" style={{ padding: '6px 0' }}>T{i + 1}</td>
                      <td className="mono c-buy" style={{ fontWeight: 650 }}>{num(t.price)}</td>
                      <td className="mono dim">RR {num(t.rr, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : null}
            {scan.holding_time ? <div className="dim" style={{ fontSize: 11, marginTop: 10 }}>{scan.holding_time.note}</div> : null}
            {scan.capital_required != null || scan.estimated_max_loss != null ? (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--border)' }}>
                <div>
                  <div className="faint" style={{ fontSize: 10 }}>Capital required</div>
                  <div className="mono" style={{ fontSize: 13, fontWeight: 650 }}>{num(scan.capital_required, 0)}</div>
                </div>
                <div>
                  <div className="faint" style={{ fontSize: 10 }}>Est. max loss</div>
                  <div className="mono c-sell" style={{ fontSize: 13, fontWeight: 650 }}>{num(scan.estimated_max_loss, 0)}</div>
                </div>
              </div>
            ) : null}
          </GlassCard>
        </div>
      </div>

      <GlassCard>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', marginBottom: 10 }}>
          <div className="label">Why this stock?</div>
          <StarRow stars={scan.stars} label={scan.star_label} />
        </div>
        {scan.elite_gate && Object.keys(scan.elite_gate).length ? (
          <div style={{ display: 'grid', gap: 6, marginBottom: scan.why_not_elite || scan.why_higher_than_next ? 12 : 0 }}>
            {Object.entries(scan.elite_gate).map(([key, passed]) => (
              <div key={key} style={{ display: 'flex', gap: 8, fontSize: 12.5 }}>
                <span className={passed ? 'c-buy' : 'c-sell'}>{passed ? '✓' : '✗'}</span>
                <span className="dim">{GATE_LABELS[key] || key}</span>
              </div>
            ))}
          </div>
        ) : null}
        {scan.why_not_elite ? (
          <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>
            <b>Why not Elite:</b> {scan.why_not_elite}
          </div>
        ) : null}
        {scan.why_higher_than_next ? (
          <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.6, marginTop: 6 }}>{scan.why_higher_than_next}</div>
        ) : null}
        {!Object.keys(scan.elite_gate || {}).length && !scan.why_not_elite && !scan.why_higher_than_next ? (
          <div className="faint" style={{ fontSize: 12 }}>
            Below the Elite/Excellent score band -- see the reasoning panel below for the full evidence breakdown.
          </div>
        ) : null}
      </GlassCard>

      {beginner?.explain_like_new ? (
        <GlassCard>
          <div className="label" style={{ marginBottom: 10 }}>Explain Like I'm New</div>
          <div style={{ display: 'grid', gap: 10, fontSize: 12.5, lineHeight: 1.6 }}>
            <div><b>What happened?</b> <span className="dim">{beginner.explain_like_new.what_happened}</span></div>
            <div><b>Why does it matter?</b> <span className="dim">{beginner.explain_like_new.why_it_matters}</span></div>
            <div><b>What should I do?</b> <span className="dim">{beginner.explain_like_new.what_to_do}</span></div>
            <div><b>What would invalidate this?</b> <span className="dim">{beginner.explain_like_new.what_would_invalidate_it}</span></div>
          </div>
        </GlassCard>
      ) : null}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 16 }}>
        <GlassCard>
          <div className="label" style={{ marginBottom: 10 }}>Reasoning — every line cites computed data</div>
          <SentenceList title="Reasons" items={a.narrative?.reasons} tone="buy" mark="✓" />
          <SentenceList title="Counter-arguments" items={a.narrative?.counter_arguments} tone="sell" mark="✗" />
          <SentenceList title="Invalidations" items={a.invalidations} tone="wait" mark="⚠" />
        </GlassCard>

        {beginner?.trade_plan_checklist?.length ? (
          <GlassCard>
            <div className="label" style={{ marginBottom: 10 }}>Trade plan checklist</div>
            <ol style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 8 }}>
              {beginner.trade_plan_checklist.map((step, i) => (
                <li key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.5 }}>{step}</li>
              ))}
            </ol>
          </GlassCard>
        ) : null}
      </div>

      {beginner?.learn?.length ? (
        <GlassCard>
          <div className="label" style={{ marginBottom: 10 }}>Learn</div>
          <div style={{ display: 'grid', gap: 12 }}>
            {beginner.learn.map((c, i) => (
              <div key={i}>
                <div style={{ fontWeight: 650, fontSize: 12.5 }}>{c.question}</div>
                <div className="dim" style={{ fontSize: 12, marginTop: 3, lineHeight: 1.6 }}>{c.answer}</div>
              </div>
            ))}
          </div>
        </GlassCard>
      ) : null}
    </div>
  )
}

function LongTermDetail({ ticker, payload }) {
  const lt = payload.detail
  if (lt.error) return <EmptyState title={`No long-term read for ${ticker}`} hint={lt.error} />

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <GlassCard style={{ padding: 20 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          <span className="mono" style={{ fontSize: 24, fontWeight: 700 }}>{num(lt.current_price)}</span>
          <Tag tone={lt.trend === 'uptrend' ? 'buy' : lt.trend === 'downtrend' ? 'sell' : 'wait'}>
            {lt.trend?.replace('_', ' ')}
          </Tag>
        </div>
        {lt.accumulation_zone ? (
          <div style={{ marginTop: 14 }}>
            <div className="label">Accumulation zone</div>
            <div className="mono" style={{ fontSize: 15, marginTop: 4 }}>
              {num(lt.accumulation_zone.low)} – {num(lt.accumulation_zone.high)}
            </div>
            <div className="faint" style={{ fontSize: 11 }}>{lt.accumulation_zone.basis}</div>
          </div>
        ) : null}
        {lt.holding_horizon ? <div className="dim" style={{ fontSize: 12, marginTop: 12 }}>{lt.holding_horizon.note}</div> : null}
      </GlassCard>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 16 }}>
        <GlassCard>
          <div className="label" style={{ marginBottom: 10 }}>Investment thesis</div>
          <SentenceList title="Supporting evidence" items={lt.thesis_points} tone="buy" mark="✓" />
          <SentenceList title="Risk factors" items={lt.risk_factors} tone="sell" mark="⚠" />
          {!lt.thesis_points?.length && !lt.risk_factors?.length ? (
            <div className="faint" style={{ fontSize: 12 }}>Not enough evidence either way right now.</div>
          ) : null}
        </GlassCard>

        <div style={{ display: 'grid', gap: 16, alignContent: 'start' }}>
          <GlassCard>
            <div className="label" style={{ marginBottom: 10 }}>Potential exit zones</div>
            {lt.exit_zones?.length ? (
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                <tbody>
                  {lt.exit_zones.map((z, i) => (
                    <tr key={i} style={{ borderTop: '1px solid var(--border)' }}>
                      <td className="mono c-buy" style={{ padding: '6px 0', fontWeight: 650 }}>{num(z.price)}</td>
                      <td className="faint" style={{ fontSize: 11 }}>{z.basis}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="faint" style={{ fontSize: 12 }}>No structural exit zones formed yet.</div>
            )}
          </GlassCard>

          {lt.position_scaling?.length ? (
            <GlassCard>
              <div className="label" style={{ marginBottom: 10 }}>Suggested position scaling</div>
              <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 8 }}>
                {lt.position_scaling.map((s, i) => (
                  <li key={i} className="dim" style={{ fontSize: 12.5, lineHeight: 1.5 }}>{s}</li>
                ))}
              </ul>
            </GlassCard>
          ) : null}
        </div>
      </div>

      <p className="faint" style={{ fontSize: 11, lineHeight: 1.6 }}>
        This is an analytical read of the daily chart, not a guarantee of future performance. Support/resistance,
        the accumulation zone, and exit zones are all derived from confirmed price structure — none are promises
        of where price will go.
      </p>
    </div>
  )
}

export default function ScannerDetail() {
  const { ticker } = useParams()
  const [searchParams] = useSearchParams()
  const mode = searchParams.get('mode') || 'intraday'

  const query = useQuery(ticker ? `scanner-detail:${ticker}:${mode}` : null, () => api.scannerDetail(ticker, mode), {
    ttl: 30_000,
  })

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>
          {ticker} <span className="faint" style={{ fontSize: 13 }}>scanner detail</span>
        </h1>
        <ModeSwitch ticker={ticker} mode={mode} />
        <div style={{ flex: 1 }} />
        <FreshnessBadge fetchedAt={query.fetchedAt} stale={query.stale} />
        <button className="btn" onClick={query.refresh}>↻ Refresh</button>
      </div>

      {query.error ? <ErrorState error={query.error} onRetry={query.refresh} /> : null}
      {query.loading ? <SkeletonCard lines={6} /> : null}

      {query.data ? (
        mode === 'long_term' ? (
          <LongTermDetail ticker={ticker} payload={query.data} />
        ) : (
          <IntradaySwingDetail ticker={ticker} mode={mode} payload={query.data} />
        )
      ) : null}
    </div>
  )
}
