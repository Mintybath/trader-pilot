// ui/OpportunityCard.jsx -- one Market Scanner result: score badge, ticker,
// verdict, entry/stop/target, RR, and a one-line reason summary. Every
// number here comes straight from server/serializers.serialize_scan_result
// -- this component only lays it out, it never computes or invents
// anything. Clicking opens the full detail (/scanner/:ticker).

import { Link } from 'react-router-dom'
import { GlassCard, Tag, VerdictTag } from './primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))

const SCORE_TONE = {
  'Very Strong Setup': 'buy',
  'Strong Setup': 'buy',
  'Watchlist Candidate': 'wait',
  Neutral: 'no_trade',
  Avoid: 'sell',
}

const STAR_COLOR = { Elite: 'var(--buy)', Excellent: 'var(--buy)', Good: 'var(--wait)', Weak: 'var(--no-trade)', Ignore: 'var(--sell)' }

function Stars({ count = 1, label }) {
  const color = STAR_COLOR[label] || 'var(--no-trade)'
  return (
    <span className="mono" style={{ fontSize: 11, letterSpacing: 1 }} title={label}>
      <span style={{ color }}>{'★'.repeat(count)}</span>
      <span style={{ color: 'var(--text-faint)' }}>{'★'.repeat(5 - count)}</span>
    </span>
  )
}

export default function OpportunityCard({ result, mode, delay = 0 }) {
  if (!result || result.error) {
    return (
      <GlassCard delay={delay} style={{ padding: 14, minWidth: 220, opacity: 0.6 }}>
        <div style={{ fontWeight: 650 }}>{result?.ticker || '--'}</div>
        <div className="c-sell" style={{ fontSize: 11, marginTop: 6 }}>{result?.error || 'no data'}</div>
      </GlassCard>
    )
  }

  const tone = SCORE_TONE[result.label] || 'no_trade'
  const cardMode = mode || result.mode || 'intraday'

  return (
    <Link to={`/scanner/${encodeURIComponent(result.ticker)}?mode=${cardMode}`} style={{ textDecoration: 'none', color: 'inherit' }}>
      <GlassCard delay={delay} style={{ padding: 14, minWidth: 240, maxWidth: 240, cursor: 'pointer' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span
            className={`mono c-${tone}`}
            style={{ fontSize: 20, fontWeight: 800, padding: '2px 8px', borderRadius: 8, background: 'rgba(255,255,255,0.05)' }}
          >
            {result.score}
          </span>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontWeight: 700, fontSize: 14 }}>{result.ticker.replace('.NS', '')}</div>
            <div className={`c-${tone}`} style={{ fontSize: 10, fontWeight: 650 }}>{result.label}</div>
          </div>
          <div style={{ flex: 1 }} />
          {result.verdict ? <VerdictTag verdict={result.verdict} size={10} /> : null}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 6 }}>
          {result.stars != null ? <Stars count={result.stars} label={result.star_label} /> : null}
          {result.company_name ? (
            <span className="faint" style={{ fontSize: 10, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {result.company_name}
            </span>
          ) : null}
        </div>

        {result.reason_summary ? (
          <div className="dim" style={{ fontSize: 11, marginTop: 10, lineHeight: 1.5, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
            {result.reason_summary}
          </div>
        ) : null}

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 6, marginTop: 12 }}>
          <div>
            <div className="faint" style={{ fontSize: 9 }}>ENTRY</div>
            <div className="mono" style={{ fontSize: 12, fontWeight: 650 }}>{num(result.entry ?? result.current_price)}</div>
          </div>
          <div>
            <div className="faint" style={{ fontSize: 9 }}>STOP</div>
            <div className="mono c-sell" style={{ fontSize: 12, fontWeight: 650 }}>{num(result.stop)}</div>
          </div>
          <div>
            <div className="faint" style={{ fontSize: 9 }}>TARGET</div>
            <div className="mono c-buy" style={{ fontSize: 12, fontWeight: 650 }}>
              {num(result.targets?.[0]?.price)}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 6, marginTop: 10, flexWrap: 'wrap' }}>
          {result.risk_reward != null ? <Tag>RR {num(result.risk_reward, 1)}</Tag> : null}
          {(result.tags || []).slice(0, 2).map((t) => (
            <Tag key={t}>{t}</Tag>
          ))}
        </div>
      </GlassCard>
    </Link>
  )
}
