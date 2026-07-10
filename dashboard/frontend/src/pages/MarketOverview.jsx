// pages/MarketOverview.jsx -- the wide view: NIFTY chart with levels, and a
// heat strip of the whole watchlist by session change / RVOL.

import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import ChartPanel from '../charts/ChartPanel'
import Sparkline from '../ui/Sparkline'
import { ErrorState, FreshnessBadge, GlassCard, Skeleton, SkeletonCard, VerdictTag } from '../ui/primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))
const pct = (v) => (v == null ? '--' : `${(v * 100).toFixed(2)}%`)

function heatColor(change) {
  if (change == null) return 'rgba(255,255,255,0.04)'
  const capped = Math.max(-0.02, Math.min(0.02, change)) / 0.02
  return capped >= 0 ? `rgba(52, 224, 161, ${0.06 + capped * 0.2})` : `rgba(255, 84, 112, ${0.06 - capped * 0.2})`
}

export default function MarketOverview() {
  const config = useQuery('config', api.config, { ttl: 600_000 })
  const overview = useQuery('overview', api.overview, { ttl: 45_000, refreshMs: 60_000 })
  const indexTicker = config.data?.index_ticker
  const indexCandles = useQuery(
    indexTicker ? `candles:${indexTicker}:15m` : null,
    () => api.candles(indexTicker, { sessions: 2 }),
    { ttl: 45_000, refreshMs: 90_000 },
  )

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12 }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>Market Overview</h1>
        <FreshnessBadge fetchedAt={overview.fetchedAt} stale={overview.stale} />
        <div style={{ flex: 1 }} />
        <button className="btn" onClick={() => { overview.refresh(); indexCandles.refresh() }}>↻ Refresh</button>
      </div>

      {overview.error ? <ErrorState error={overview.error} onRetry={overview.refresh} /> : null}

      <GlassCard style={{ padding: 14 }}>
        <div className="label" style={{ padding: '4px 4px 8px' }}>
          NIFTY 50 · 15m · support/resistance from confirmed swings
        </div>
        {indexCandles.data ? <ChartPanel candles={indexCandles.data} height={380} /> : <Skeleton height={380} />}
      </GlassCard>

      <div className="label">Watchlist heat · session change</div>
      {overview.data ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(190px, 1fr))', gap: 10 }}>
          {overview.data.tickers.map((t, i) => (
            <Link key={t.ticker} to={`/analysis/${encodeURIComponent(t.ticker)}`} style={{ textDecoration: 'none', color: 'inherit' }}>
              <GlassCard delay={i * 0.03} style={{ padding: 14, background: heatColor(t.session_change_pct) }}>
                {t.error ? (
                  <>
                    <div style={{ fontWeight: 650 }}>{t.ticker}</div>
                    <div className="c-sell" style={{ fontSize: 11, marginTop: 4 }}>{t.error}</div>
                  </>
                ) : (
                  <>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ fontWeight: 650 }}>{t.ticker.replace('.NS', '')}</span>
                      <VerdictTag verdict={t.signal} size={10} />
                    </div>
                    <div className="mono" style={{ fontSize: 17, fontWeight: 650, marginTop: 6 }}>{num(t.price)}</div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span className={t.session_change_pct >= 0 ? 'c-buy' : 'c-sell'} style={{ fontSize: 11 }}>
                        {pct(t.session_change_pct)}
                      </span>
                      <span className="faint" style={{ fontSize: 10 }}>vol {num(t.vol_ratio, 1)}x</span>
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <Sparkline values={t.spark} width={150} height={26} />
                    </div>
                  </>
                )}
              </GlassCard>
            </Link>
          ))}
        </div>
      ) : (
        <SkeletonCard lines={3} />
      )}
    </div>
  )
}
