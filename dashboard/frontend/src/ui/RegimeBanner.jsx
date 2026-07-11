// ui/RegimeBanner.jsx -- "what kind of day is this," market-wide, at the
// top of the Market Scanner homepage. Direction/volatility/day-type are
// three ORTHOGONAL reads (a day can honestly be several at once), each
// with its own reasoning sentences straight from the backend -- nothing
// here is computed client-side, this only renders what regime.classifier
// already decided.

import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import { GlassCard, Skeleton, Tag } from './primitives'

const DIRECTION_TONE = {
  'Strong Bull Trend': 'buy',
  'Weak Bull Trend': 'buy',
  'Strong Bear Trend': 'sell',
  'Weak Bear Trend': 'sell',
  'Range Bound': 'wait',
}

const VOLATILITY_TONE = { High: 'sell', Normal: 'wait', Low: 'buy' }

function Badge({ label, tone }) {
  return (
    <span
      className={`mono c-${tone}`}
      style={{
        fontSize: 12,
        fontWeight: 700,
        letterSpacing: '0.02em',
        padding: '4px 11px',
        borderRadius: 999,
        background: `var(--${tone}-dim, rgba(255,255,255,0.06))`,
        border: '1px solid currentColor',
      }}
    >
      {label}
    </span>
  )
}

export default function RegimeBanner() {
  const regime = useQuery('market:regime', api.marketRegime, { ttl: 120_000, refreshMs: 300_000 })
  const r = regime.data

  if (regime.loading) {
    return <Skeleton height={72} />
  }
  if (regime.error || !r || r.error) {
    // Regime is supplementary context -- its own fetch trouble must never
    // block the rest of the Scanner page, so this degrades to nothing
    // rather than an alarming error card.
    return null
  }

  const allReasons = [...(r.direction_reasons || []), ...(r.volatility_reasons || []), ...(r.day_type_reasons || [])]

  return (
    <GlassCard style={{ display: 'grid', gap: 10 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <div className="label" style={{ marginRight: 2 }}>Today's regime</div>
        <Badge label={r.direction_label} tone={DIRECTION_TONE[r.direction_label] || 'wait'} />
        <Badge label={`${r.volatility_label} Volatility`} tone={VOLATILITY_TONE[r.volatility_label] || 'wait'} />
        <Badge label={r.day_type_label} tone="wait" />
        {r.universe_breadth != null ? (
          <span className="faint mono" style={{ fontSize: 11 }}>
            universe breadth {r.universe_breadth > 0 ? '+' : ''}
            {r.universe_breadth.toFixed(0)}
          </span>
        ) : null}
        {r.vix_value != null ? (
          <span className="faint mono" style={{ fontSize: 11 }}>· India VIX {r.vix_value.toFixed(1)}</span>
        ) : null}
      </div>

      {allReasons.length ? (
        <div className="dim" style={{ fontSize: 12, lineHeight: 1.6 }}>
          {allReasons.join(' ')}
        </div>
      ) : null}

      {r.suggested_strategies?.length || r.caution_strategies?.length ? (
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          {r.suggested_strategies?.length ? (
            <>
              <span className="faint" style={{ fontSize: 10 }}>favor:</span>
              {r.suggested_strategies.map((s) => (
                <Tag key={s} tone="buy">{s}</Tag>
              ))}
            </>
          ) : null}
          {r.caution_strategies?.length ? (
            <>
              <span className="faint" style={{ fontSize: 10, marginLeft: 6 }}>caution:</span>
              {r.caution_strategies.map((s) => (
                <Tag key={s} tone="sell">{s}</Tag>
              ))}
            </>
          ) : null}
        </div>
      ) : null}
    </GlassCard>
  )
}
