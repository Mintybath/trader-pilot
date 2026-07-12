// pages/Dashboard.jsx -- the landing view: market pulse, live signals from
// the watchlist, open paper trades, account risk guards, and performance
// at a glance.

import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import Sparkline from '../ui/Sparkline'
import { EmptyState, ErrorState, FreshnessBadge, GlassCard, SkeletonCard, StatTile, VerdictTag } from '../ui/primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))
const pct = (v) => (v == null ? '--' : `${(v * 100).toFixed(2)}%`)

function IndexHero({ overview }) {
  const idx = overview?.index
  if (!idx) return <SkeletonCard lines={2} />
  return (
    <GlassCard style={{ display: 'flex', alignItems: 'center', gap: 24, padding: 22 }}>
      <div>
        <div className="label">NIFTY 50 · market backdrop</div>
        <div className="mono" style={{ fontSize: 34, fontWeight: 700, marginTop: 4 }}>
          {idx.error ? '--' : num(idx.current_price)}
        </div>
        <div className="dim" style={{ fontSize: 12 }}>
          {idx.error || `trend: ${idx.trend?.replace('_', ' ')}`}
        </div>
      </div>
      <div style={{ flex: 1 }} />
      <div className="faint" style={{ fontSize: 11, maxWidth: 260, lineHeight: 1.5 }}>
        The index gets no BUY/SELL signals — it has no traded volume, so the volume rules can't be honestly
        evaluated. It sets the day's context.
      </div>
    </GlassCard>
  )
}

function SignalGrid({ overview }) {
  if (!overview) return <SkeletonCard lines={4} />
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: 12 }}>
      {overview.tickers.map((t, i) =>
        t.error ? (
          <GlassCard key={t.ticker} delay={i * 0.04} style={{ padding: 14 }}>
            <div style={{ fontWeight: 650 }}>{t.ticker}</div>
            <div className="c-sell" style={{ fontSize: 11, marginTop: 6 }}>{t.error}</div>
          </GlassCard>
        ) : (
          <Link key={t.ticker} to={`/analysis/${encodeURIComponent(t.ticker)}`} style={{ textDecoration: 'none', color: 'inherit' }}>
            <GlassCard delay={i * 0.04} style={{ padding: 14, cursor: 'pointer' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ fontWeight: 650 }}>{t.ticker.replace('.NS', '')}</div>
                <VerdictTag verdict={t.signal} size={11} />
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', marginTop: 8 }}>
                <div>
                  <div className="mono" style={{ fontSize: 18, fontWeight: 650 }}>{num(t.price)}</div>
                  <div className={t.session_change_pct >= 0 ? 'c-buy' : 'c-sell'} style={{ fontSize: 11 }}>
                    {t.session_change_pct >= 0 ? '▲' : '▼'} {pct(Math.abs(t.session_change_pct))} today
                  </div>
                </div>
                <Sparkline values={t.spark} width={84} height={26} />
              </div>
            </GlassCard>
          </Link>
        ),
      )}
    </div>
  )
}

const THESIS_TONE = { improving: 'c-buy', weakening: 'c-wait', unchanged: 'dim', unknown: 'faint' }

function ThesisNote({ thesis }) {
  if (!thesis) return null
  return (
    <div className={THESIS_TONE[thesis.status] || 'dim'} style={{ fontSize: 11, width: '100%', lineHeight: 1.5 }}>
      <b style={{ textTransform: 'capitalize' }}>{thesis.status}:</b> {thesis.reasons?.[0]}
    </div>
  )
}

function OpenTrades({ trades }) {
  if (!trades) return <SkeletonCard lines={3} />
  if (!trades.length)
    return <EmptyState title="No open paper trades" hint="When the rule engine fires a BUY or SELL, it's logged here automatically." />
  return (
    <div style={{ display: 'grid', gap: 10 }}>
      {trades.map((t) => (
        <GlassCard key={t.id} style={{ padding: 14, display: 'flex', gap: 14, alignItems: 'center', flexWrap: 'wrap' }}>
          <VerdictTag verdict={t.signal_type} size={11} />
          <div style={{ fontWeight: 650 }}>{t.ticker}</div>
          <div className="mono dim" style={{ fontSize: 12 }}>
            entry {num(t.entry_price)} · stop {num(t.stop_price)} · target {num(t.target_price)}
          </div>
          <div style={{ flex: 1 }} />
          {t.events?.length ? (
            <span className="c-wait" style={{ fontSize: 11 }}>
              {t.events[t.events.length - 1].event_type.replaceAll('_', ' ').toLowerCase()}
            </span>
          ) : null}
          <Link to="/journal" className="faint" style={{ fontSize: 11 }}>journal →</Link>
          <ThesisNote thesis={t.thesis_status} />
        </GlassCard>
      ))}
    </div>
  )
}

function RiskStatus({ status }) {
  if (!status) return <SkeletonCard lines={2} />
  const dl = status.daily_loss
  const ex = status.exposure
  return (
    <GlassCard>
      <div className="label" style={{ marginBottom: 8 }}>Risk guards</div>
      <div className={dl.breached ? 'c-sell' : 'c-buy'} style={{ fontSize: 13, fontWeight: 650 }}>
        {dl.breached ? '⛔ Daily loss limit hit' : '✓ Inside daily loss limit'}
      </div>
      <div className="dim" style={{ fontSize: 12, marginTop: 4 }}>{dl.note}</div>
      <div className={ex.at_limit ? 'c-wait' : 'dim'} style={{ fontSize: 12, marginTop: 10 }}>{ex.note}</div>
    </GlassCard>
  )
}

export default function Dashboard() {
  const overview = useQuery('overview', api.overview, { ttl: 45_000, refreshMs: 60_000 })
  const open = useQuery('journal:open', api.openTrades, { ttl: 30_000, refreshMs: 90_000 })
  const summary = useQuery('analytics:summary', api.analyticsSummary, { ttl: 60_000 })
  const risk = useQuery('risk:status', api.riskStatus, { ttl: 60_000 })

  const s = summary.data

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12 }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>Dashboard</h1>
        <FreshnessBadge fetchedAt={overview.fetchedAt} stale={overview.stale} />
        <div style={{ flex: 1 }} />
        <button className="btn" onClick={overview.refresh}>↻ Refresh</button>
      </div>

      {overview.error ? <ErrorState error={overview.error} onRetry={overview.refresh} /> : null}

      <IndexHero overview={overview.data} />

      <div className="label">Watchlist signals</div>
      <SignalGrid overview={overview.data} />

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 2fr) minmax(260px, 1fr)', gap: 16 }}>
        <div>
          <div className="label" style={{ marginBottom: 10 }}>Open paper trades</div>
          <OpenTrades trades={open.data} />
        </div>
        <div style={{ display: 'grid', gap: 16, alignContent: 'start' }}>
          <RiskStatus status={risk.data} />
          {s ? (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <StatTile label="Win rate" value={s.win_rate == null ? '--' : `${Math.round(s.win_rate * 100)}%`} sub={`${s.closed} closed`} />
              <StatTile
                label="Net R"
                value={s.net_r == null ? '--' : s.net_r.toFixed(1)}
                tone={s.net_r > 0 ? 'buy' : s.net_r < 0 ? 'sell' : undefined}
                sub="all time"
              />
            </div>
          ) : (
            <SkeletonCard lines={2} />
          )}
        </div>
      </div>
    </div>
  )
}
