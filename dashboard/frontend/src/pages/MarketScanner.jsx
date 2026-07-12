// pages/MarketScanner.jsx -- the app's landing page. Continuously evaluates
// the configured universe and ranks setups by evidence quality -- never a
// prediction, never a guarantee. Two halves: the dashboard's 7 curated
// sections (one combined /scanner/dashboard call, not 7 separate scans),
// and a full mode+filter browser below for open-ended exploration.

import { useMemo, useState } from 'react'
import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import OpportunityCard from '../ui/OpportunityCard'
import FilterBar from '../ui/FilterBar'
import RegimeBanner from '../ui/RegimeBanner'
import { EmptyState, ErrorState, FreshnessBadge, GlassCard, Skeleton } from '../ui/primitives'

const MODES = [
  { value: 'intraday', label: 'Intraday' },
  { value: 'swing', label: 'Swing' },
  { value: 'long-term', label: 'Long Term' },
]

function DayRecommendationBanner({ rec, loading }) {
  if (loading) return <Skeleton height={64} />
  if (!rec) return null
  const isTrade = rec.verdict === 'TRADE'
  return (
    <GlassCard
      style={{
        padding: 18,
        borderColor: isTrade ? 'rgba(52,224,161,0.35)' : 'rgba(255,193,77,0.35)',
        display: 'flex',
        gap: 16,
        alignItems: 'center',
        flexWrap: 'wrap',
      }}
    >
      <span className={isTrade ? 'c-buy' : 'c-wait'} style={{ fontSize: 13, fontWeight: 800, letterSpacing: '0.04em' }}>
        {isTrade ? '✓ TODAY: TRADE' : '⏸ TODAY: NO TRADE'}
      </span>
      <span className="dim" style={{ fontSize: 12.5, lineHeight: 1.6, flex: 1, minWidth: 260 }}>{rec.reason}</span>
    </GlassCard>
  )
}

function Row({ title, hint, items, mode, loading }) {
  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginBottom: 10 }}>
        <div className="label">{title}</div>
        {hint ? <span className="faint" style={{ fontSize: 10 }}>{hint}</span> : null}
      </div>
      {loading ? (
        <div style={{ display: 'flex', gap: 12 }}>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} height={150} width={240} style={{ flexShrink: 0 }} />
          ))}
        </div>
      ) : !items?.length ? (
        <EmptyState title="Nothing here right now" hint="Conditions in the current universe don't meet this section's criteria today." />
      ) : (
        <div style={{ display: 'flex', gap: 12, overflowX: 'auto', paddingBottom: 6 }}>
          {items.map((r, i) => (
            <div key={r.ticker + i} style={{ flexShrink: 0 }}>
              <OpportunityCard result={r} mode={mode} delay={i * 0.02} />
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function MarketScanner() {
  const dashboard = useQuery('scanner:dashboard', api.scannerDashboard, { ttl: 60_000, refreshMs: 90_000 })
  const filtersMeta = useQuery('scanner:filters', api.scannerFilters, { ttl: 600_000 })

  const [browseMode, setBrowseMode] = useState('intraday')
  const [selectedFilters, setSelectedFilters] = useState(() => new Set())

  const filterKey = useMemo(() => [...selectedFilters].sort().join(','), [selectedFilters])
  const browse = useQuery(
    `scanner:browse:${browseMode}:${filterKey}`,
    () => api.scannerScan(browseMode, [...selectedFilters]),
    { ttl: 45_000, refreshMs: 90_000 },
  )

  const toggleFilter = (f) =>
    setSelectedFilters((prev) => {
      const next = new Set(prev)
      next.has(f) ? next.delete(f) : next.add(f)
      return next
    })

  const d = dashboard.data

  return (
    <div style={{ display: 'grid', gap: 24 }}>
      <div>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
          <h1 style={{ margin: 0, fontSize: 22 }}>Market Scanner</h1>
          <FreshnessBadge fetchedAt={dashboard.fetchedAt} stale={dashboard.stale} />
          <div style={{ flex: 1 }} />
          <button className="btn" onClick={dashboard.refresh}>↻ Rescan</button>
        </div>
        <p className="dim" style={{ fontSize: 12, maxWidth: 720, marginTop: 8, lineHeight: 1.6 }}>
          Continuously ranks the configured universe by evidence quality — current evidence favors buyers or
          sellers, it never predicts what happens next. This is an analytical tool to assist decision-making,
          not a guarantee of future market performance.
        </p>
      </div>

      <DayRecommendationBanner rec={d?.day_recommendation} loading={dashboard.loading} />

      <RegimeBanner />

      {dashboard.error ? <ErrorState error={dashboard.error} onRetry={dashboard.refresh} /> : null}

      <Row title="Top Intraday Opportunities" mode="intraday" items={d?.top_intraday} loading={dashboard.loading} />
      <Row title="Top Swing Opportunities" mode="swing" items={d?.top_swing} loading={dashboard.loading} />
      <Row title="Top Long-Term Opportunities" mode="long_term" items={d?.top_long_term} loading={dashboard.loading} />
      <Row title="Most Active Stocks" hint="by candle volume ratio" mode="intraday" items={d?.most_active} loading={dashboard.loading} />
      <Row title="Highest Relative Volume" hint="vs. same time on prior sessions" mode="intraday" items={d?.highest_relative_volume} loading={dashboard.loading} />
      <Row title="Recent Breakouts" mode="intraday" items={d?.recent_breakouts} loading={dashboard.loading} />
      <Row title="Potential Reversals" hint="a change of character just printed" mode="intraday" items={d?.potential_reversals} loading={dashboard.loading} />

      <GlassCard style={{ display: 'grid', gap: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <div className="label">Browse the full universe</div>
          <div style={{ display: 'flex', gap: 4 }}>
            {MODES.map((m) => (
              <button
                key={m.value}
                className="btn"
                style={{
                  padding: '5px 12px',
                  fontSize: 11,
                  ...(browseMode === m.value ? { borderColor: 'var(--accent-a)', color: 'var(--accent-a)' } : {}),
                }}
                onClick={() => setBrowseMode(m.value)}
              >
                {m.label}
              </button>
            ))}
          </div>
          <div style={{ flex: 1 }} />
          <span className="faint" style={{ fontSize: 11 }}>{browse.data?.count ?? 0} matching</span>
        </div>

        <FilterBar available={filtersMeta.data?.filters} selected={selectedFilters} onToggle={toggleFilter} />

        {browse.error ? (
          <ErrorState error={browse.error} onRetry={browse.refresh} />
        ) : browse.loading ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 12 }}>
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} height={150} />)}
          </div>
        ) : !browse.data?.results?.length ? (
          <EmptyState title="No matches" hint="Try removing a filter, or check back after the next candle closes." />
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 12 }}>
            {browse.data.results.map((r, i) => (
              <OpportunityCard key={r.ticker + i} result={r} mode={browseMode === 'long-term' ? 'long_term' : browseMode} delay={i * 0.015} />
            ))}
          </div>
        )}
      </GlassCard>
    </div>
  )
}
