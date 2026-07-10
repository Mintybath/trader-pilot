// pages/Watchlist.jsx -- manage the tickers the dashboard watches. Add,
// remove, reorder; each row shows the live mini-state from the overview.

import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { invalidate, useQuery } from '../lib/query'
import Sparkline from '../ui/Sparkline'
import { ErrorState, GlassCard, SkeletonCard, VerdictTag } from '../ui/primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))

export default function Watchlist() {
  const watchlist = useQuery('watchlist', api.watchlist, { ttl: 30_000 })
  const overview = useQuery('overview', api.overview, { ttl: 45_000, refreshMs: 90_000 })
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const byTicker = Object.fromEntries((overview.data?.tickers ?? []).map((t) => [t.ticker, t]))
  const rows = watchlist.data?.tickers ?? []

  const mutate = async (fn) => {
    setBusy(true)
    setError(null)
    try {
      await fn()
      invalidate('watchlist')
      invalidate('overview')
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  const add = () => draft.trim() && mutate(() => api.addTicker(draft.trim())).then(() => setDraft(''))
  const move = (index, delta) => {
    const order = rows.map((r) => r.ticker)
    const target = index + delta
    if (target < 0 || target >= order.length) return
    ;[order[index], order[target]] = [order[target], order[index]]
    mutate(() => api.reorderWatchlist(order))
  }

  return (
    <div style={{ display: 'grid', gap: 16, maxWidth: 900 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <h1 style={{ margin: 0, fontSize: 20 }}>Watchlist</h1>
        <div style={{ flex: 1 }} />
        <input
          className="input"
          placeholder="Add NSE ticker, e.g. SBIN.NS"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && add()}
          style={{ width: 220 }}
        />
        <button className="btn primary" disabled={busy || !draft.trim()} onClick={add}>
          + Add
        </button>
      </div>

      {error ? <ErrorState error={error} /> : null}
      <div className="faint" style={{ fontSize: 11 }}>
        The CLI keeps using config.py's list; this list belongs to the dashboard. Use SYMBOL.NS for NSE stocks.
      </div>

      {!watchlist.data ? (
        <SkeletonCard lines={4} />
      ) : rows.length === 0 ? (
        <GlassCard><div className="dim">Watchlist is empty — add a ticker above.</div></GlassCard>
      ) : (
        <div style={{ display: 'grid', gap: 8 }}>
          {rows.map((row, i) => {
            const live = byTicker[row.ticker]
            return (
              <GlassCard key={row.ticker} delay={i * 0.03} style={{ padding: 12, display: 'flex', alignItems: 'center', gap: 14 }}>
                <div style={{ display: 'grid', gap: 2 }}>
                  <button className="btn" style={{ padding: '0 6px', fontSize: 10 }} disabled={i === 0 || busy} onClick={() => move(i, -1)}>▲</button>
                  <button className="btn" style={{ padding: '0 6px', fontSize: 10 }} disabled={i === rows.length - 1 || busy} onClick={() => move(i, 1)}>▼</button>
                </div>
                <Link to={`/analysis/${encodeURIComponent(row.ticker)}`} style={{ textDecoration: 'none', color: 'inherit', fontWeight: 650, width: 130 }}>
                  {row.ticker}
                </Link>
                {live && !live.error ? (
                  <>
                    <span className="mono" style={{ width: 90 }}>{num(live.price)}</span>
                    <span className={live.session_change_pct >= 0 ? 'c-buy' : 'c-sell'} style={{ fontSize: 12, width: 70 }}>
                      {live.session_change_pct >= 0 ? '+' : ''}{(live.session_change_pct * 100).toFixed(2)}%
                    </span>
                    <VerdictTag verdict={live.signal} size={10} />
                    <span className="faint" style={{ fontSize: 11, width: 80 }}>trend: {live.trend?.replace('_', ' ')}</span>
                    <Sparkline values={live.spark} width={110} height={26} />
                  </>
                ) : (
                  <span className="faint" style={{ fontSize: 11 }}>{live?.error || 'loading…'}</span>
                )}
                <div style={{ flex: 1 }} />
                <button className="btn danger" disabled={busy} onClick={() => mutate(() => api.removeTicker(row.ticker))}>
                  remove
                </button>
              </GlassCard>
            )
          })}
        </div>
      )}
    </div>
  )
}
