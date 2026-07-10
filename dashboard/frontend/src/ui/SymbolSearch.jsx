// ui/SymbolSearch.jsx -- the global "jump to any symbol" box (Step 6's
// "change ticker from anywhere" entry point). Debounced fuzzy search
// against /api/v1/symbols/search, navigates straight into Trade Analysis
// on pick -- the query-layer's ticker-keyed cache already makes every
// panel on that page reactive to the new selection, so no other wiring is
// needed for the chart/indicators/signal/risk to update.

import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'

const ASSET_LABEL = {
  equity: 'Stock',
  etf: 'ETF',
  index: 'Index',
  crypto: 'Crypto',
  future: 'Future',
  currency: 'FX',
  mutualfund: 'Fund',
  unknown: '',
}

export default function SymbolSearch() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [highlighted, setHighlighted] = useState(0)
  const rootRef = useRef(null)
  const debounceRef = useRef(null)

  useEffect(() => {
    if (query.trim().length < 2) {
      setResults([])
      return undefined
    }
    setLoading(true)
    clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(async () => {
      try {
        const body = await api.searchSymbols(query.trim(), 8)
        setResults(body.results)
        setHighlighted(0)
      } catch {
        setResults([])
      } finally {
        setLoading(false)
      }
    }, 250)
    return () => clearTimeout(debounceRef.current)
  }, [query])

  useEffect(() => {
    const onClickOutside = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onClickOutside)
    return () => document.removeEventListener('mousedown', onClickOutside)
  }, [])

  const pick = (symbol) => {
    setOpen(false)
    setQuery('')
    setResults([])
    // TradeAnalysis.jsx records "recently viewed" itself on mount/ticker
    // change -- it's the funnel every navigation route into that page
    // passes through, so this component doesn't need its own duplicate call.
    navigate(`/analysis/${encodeURIComponent(symbol)}`)
  }

  const onKeyDown = (e) => {
    if (!results.length) return
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setHighlighted((h) => Math.min(h + 1, results.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setHighlighted((h) => Math.max(h - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      pick(results[highlighted].symbol)
    } else if (e.key === 'Escape') {
      setOpen(false)
    }
  }

  return (
    <div ref={rootRef} style={{ position: 'relative', width: 260 }}>
      <input
        className="input"
        placeholder="Search any symbol… (⌘K)"
        value={query}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setQuery(e.target.value)
          setOpen(true)
        }}
        onKeyDown={onKeyDown}
        style={{ width: '100%', fontSize: 12 }}
      />
      {open && (query.trim().length >= 2 || loading) ? (
        <div
          className="glass"
          style={{
            position: 'absolute',
            top: 'calc(100% + 6px)',
            right: 0,
            width: 340,
            maxHeight: 360,
            overflowY: 'auto',
            padding: 6,
            zIndex: 20,
          }}
        >
          {loading && !results.length ? (
            <div className="faint" style={{ padding: 10, fontSize: 12 }}>Searching…</div>
          ) : results.length === 0 ? (
            <div className="faint" style={{ padding: 10, fontSize: 12 }}>No matches for "{query}"</div>
          ) : (
            results.map((r, i) => (
              <div
                key={r.symbol + i}
                onMouseDown={() => pick(r.symbol)}
                onMouseEnter={() => setHighlighted(i)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '8px 10px',
                  borderRadius: 8,
                  cursor: 'pointer',
                  background: i === highlighted ? 'rgba(255,255,255,0.06)' : 'transparent',
                }}
              >
                <span className="mono" style={{ fontWeight: 700, fontSize: 12, width: 90, flexShrink: 0 }}>
                  {r.symbol}
                </span>
                <span className="dim" style={{ fontSize: 12, flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {r.name || '—'}
                </span>
                <span className="faint" style={{ fontSize: 10, flexShrink: 0 }}>
                  {ASSET_LABEL[r.asset_type] || ''} {r.exchange ? `· ${r.exchange}` : ''}
                </span>
              </div>
            ))
          )}
        </div>
      ) : null}
    </div>
  )
}
