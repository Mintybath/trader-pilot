// ui/primitives.jsx -- the shared building blocks: glass cards, stat tiles,
// tags, skeletons, empty/error states. Everything styles itself from
// design/tokens.css variables.

import { useCallback } from 'react'
import { motion } from 'framer-motion'

/** GlassCard: the floating surface everything sits on. Pointer-tracked
 * radial light via the .lit class + --mx/--my custom properties. */
export function GlassCard({ children, style, className = '', delay = 0, ...rest }) {
  const onMouseMove = useCallback((e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    e.currentTarget.style.setProperty('--mx', `${((e.clientX - rect.left) / rect.width) * 100}%`)
    e.currentTarget.style.setProperty('--my', `${((e.clientY - rect.top) / rect.height) * 100}%`)
  }, [])

  return (
    <motion.div
      className={`glass lit ${className}`}
      style={{ padding: 18, ...style }}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: [0.22, 1, 0.36, 1] }}
      onMouseMove={onMouseMove}
      {...rest}
    >
      {children}
    </motion.div>
  )
}

export function StatTile({ label, value, sub, tone, delay = 0 }) {
  return (
    <GlassCard delay={delay} style={{ padding: '14px 18px', minWidth: 130 }}>
      <div className="label">{label}</div>
      <div className={`mono ${tone ? `c-${tone}` : ''}`} style={{ fontSize: 24, fontWeight: 650, marginTop: 4 }}>
        {value}
      </div>
      {sub ? (
        <div className="faint" style={{ fontSize: 11, marginTop: 2 }}>
          {sub}
        </div>
      ) : null}
    </GlassCard>
  )
}

const VERDICT_TONE = { BUY: 'buy', SELL: 'sell', WAIT: 'wait', NO_TRADE: 'no_trade' }

export function VerdictTag({ verdict, size = 13 }) {
  const tone = VERDICT_TONE[verdict] || 'no_trade'
  return (
    <span
      className={`mono c-${tone}`}
      style={{
        fontSize: size,
        fontWeight: 700,
        letterSpacing: '0.04em',
        padding: '3px 10px',
        borderRadius: 999,
        background: `var(--${tone.replace('_', '-')}-dim, rgba(255,255,255,0.06))`,
        border: '1px solid currentColor',
      }}
    >
      {verdict?.replace('_', ' ')}
    </span>
  )
}

export function Tag({ children, tone = 'dim' }) {
  return (
    <span
      className={tone === 'dim' ? 'dim' : `c-${tone}`}
      style={{
        fontSize: 11,
        fontWeight: 600,
        padding: '2px 8px',
        borderRadius: 999,
        background: 'rgba(255,255,255,0.05)',
        border: '1px solid var(--border)',
        whiteSpace: 'nowrap',
      }}
    >
      {children}
    </span>
  )
}

export function Skeleton({ height = 16, width = '100%', style }) {
  return <div className="skeleton" style={{ height, width, ...style }} />
}

export function SkeletonCard({ lines = 3, height = 16 }) {
  return (
    <div className="glass" style={{ padding: 18, display: 'grid', gap: 10 }}>
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} height={height} width={`${100 - i * 18}%`} />
      ))}
    </div>
  )
}

export function EmptyState({ title, hint }) {
  return (
    <div className="glass" style={{ padding: 32, textAlign: 'center' }}>
      <div style={{ fontSize: 15, fontWeight: 600 }}>{title}</div>
      {hint ? (
        <div className="dim" style={{ marginTop: 6, fontSize: 13 }}>
          {hint}
        </div>
      ) : null}
    </div>
  )
}

export function ErrorState({ error, onRetry }) {
  return (
    <div className="glass" style={{ padding: 24, textAlign: 'center', borderColor: 'rgba(255,84,112,0.35)' }}>
      <div className="c-sell" style={{ fontWeight: 650 }}>
        {error?.code === 'FETCH_FAILED' ? 'Market data fetch failed' : 'Something went wrong'}
      </div>
      <div className="dim" style={{ marginTop: 6, fontSize: 12, maxWidth: 480, marginInline: 'auto' }}>
        {error?.message || String(error)}
      </div>
      {onRetry ? (
        <button className="btn" style={{ marginTop: 14 }} onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  )
}

/** Data-age badge: honest about staleness, never silently stale. */
export function FreshnessBadge({ fetchedAt, stale }) {
  if (!fetchedAt) return null
  const seconds = Math.max(0, Math.round((Date.now() - fetchedAt) / 1000))
  const text = seconds < 60 ? `${seconds}s ago` : `${Math.round(seconds / 60)}m ago`
  return (
    <span className={stale ? 'c-wait' : 'faint'} style={{ fontSize: 11 }}>
      {stale ? `stale · ${text}` : text}
    </span>
  )
}
