// pages/Analytics.jsx -- performance analytics, all in R (the journal has
// no share counts; the backend never fakes a currency P&L and neither does
// this page). Charts are small dependency-free SVGs.

import { api } from '../lib/api'
import { useQuery } from '../lib/query'
import { EmptyState, GlassCard, SkeletonCard, StatTile } from '../ui/primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))

function EquityCurve({ curve, width = 720, height = 220 }) {
  if (!curve?.length) return <EmptyState title="No closed trades yet" hint="The equity curve draws itself as outcomes land." />
  const values = [0, ...curve.map((p) => p.cum_r)]
  const min = Math.min(...values, 0)
  const max = Math.max(...values, 0.5)
  const span = max - min
  const x = (i) => (i / (values.length - 1)) * (width - 20) + 10
  const y = (v) => height - 24 - ((v - min) / span) * (height - 40)
  const d = values.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ')
  const last = values[values.length - 1]
  const color = last >= 0 ? 'var(--buy)' : 'var(--sell)'

  return (
    <svg viewBox={`0 0 ${width} ${height}`} style={{ width: '100%', height: 'auto' }}>
      <line x1="10" x2={width - 10} y1={y(0)} y2={y(0)} stroke="rgba(255,255,255,0.12)" strokeDasharray="4 4" />
      <path d={`${d} L${x(values.length - 1)},${y(min)} L10,${y(min)} Z`} fill={color} opacity="0.08" />
      <path d={d} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
      <text x={width - 12} y={y(last) - 8} textAnchor="end" fill={color} fontSize="12" fontFamily="var(--font-mono)" fontWeight="700">
        {last >= 0 ? '+' : ''}{last.toFixed(1)}R
      </text>
      <text x="12" y={y(0) - 6} fill="var(--text-faint)" fontSize="10">0R</text>
    </svg>
  )
}

function Distribution({ bins }) {
  if (!bins?.length) return <div className="faint" style={{ fontSize: 12 }}>No data yet.</div>
  const maxCount = Math.max(...bins.map((b) => b.count), 1)
  return (
    <div style={{ display: 'flex', gap: 4, alignItems: 'flex-end', height: 120 }}>
      {bins.map((b) => (
        <div key={b.bin_low} style={{ flex: 1, textAlign: 'center' }}>
          <div
            title={`${b.count} trade(s) between ${b.bin_low}R and ${b.bin_high}R`}
            style={{
              height: `${(b.count / maxCount) * 96}px`,
              minHeight: b.count ? 4 : 1,
              borderRadius: 4,
              background: b.bin_low >= 0 ? 'var(--buy)' : 'var(--sell)',
              opacity: b.count ? 0.85 : 0.15,
            }}
          />
          <div className="faint" style={{ fontSize: 9, marginTop: 4 }}>{b.bin_low}</div>
        </div>
      ))}
    </div>
  )
}

function CalendarHeat({ days }) {
  if (!days?.length) return <div className="faint" style={{ fontSize: 12 }}>No data yet.</div>
  const maxAbs = Math.max(...days.map((d) => Math.abs(d.net_r)), 0.5)
  return (
    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
      {days.map((d) => {
        const t = d.net_r / maxAbs
        const bg = t >= 0 ? `rgba(52,224,161,${0.12 + t * 0.55})` : `rgba(255,84,112,${0.12 - t * 0.55})`
        return (
          <div
            key={d.date}
            title={`${d.date}: ${d.trades} trade(s), net ${d.net_r >= 0 ? '+' : ''}${d.net_r.toFixed(2)}R`}
            style={{ width: 32, height: 32, borderRadius: 7, background: bg, border: '1px solid var(--border)', display: 'grid', placeItems: 'center' }}
          >
            <span className="mono" style={{ fontSize: 9 }}>{d.date.slice(8)}</span>
          </div>
        )
      })}
    </div>
  )
}

function BreakdownTable({ title, rows, keyLabel }) {
  return (
    <GlassCard>
      <div className="label" style={{ marginBottom: 8 }}>{title}</div>
      {!rows?.length ? (
        <div className="faint" style={{ fontSize: 12 }}>No data yet.</div>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr className="faint" style={{ textAlign: 'left', fontSize: 10 }}>
              <th style={{ padding: '4px 6px' }}>{keyLabel}</th>
              <th style={{ padding: '4px 6px' }}>trades</th>
              <th style={{ padding: '4px 6px' }}>win%</th>
              <th style={{ padding: '4px 6px' }}>net R</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} style={{ borderTop: '1px solid var(--border)' }}>
                <td style={{ padding: '6px', fontWeight: 600 }}>{r.key.replaceAll('_', ' ')}</td>
                <td className="mono dim" style={{ padding: '6px' }}>{r.trades}</td>
                <td className="mono dim" style={{ padding: '6px' }}>{r.win_rate == null ? '--' : `${Math.round(r.win_rate * 100)}%`}</td>
                <td className={`mono ${r.net_r > 0 ? 'c-buy' : r.net_r < 0 ? 'c-sell' : 'dim'}`} style={{ padding: '6px', fontWeight: 650 }}>
                  {r.net_r >= 0 ? '+' : ''}{num(r.net_r, 1)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </GlassCard>
  )
}

const TREND_TONE = { improving: 'c-buy', worsening: 'c-sell', steady: 'dim' }

function CoachSection({ coach }) {
  if (!coach) return <SkeletonCard lines={3} />
  const { counter_trend: ct, mistake_trend: trend, top_insight: top } = coach

  return (
    <GlassCard>
      <div className="label" style={{ marginBottom: 10 }}>Personal Coach</div>

      {top ? (
        <div style={{ marginBottom: 14, padding: 12, borderRadius: 10, background: 'rgba(255,84,112,0.06)', border: '1px solid rgba(255,84,112,0.25)' }}>
          <div className="c-sell" style={{ fontWeight: 700, fontSize: 12.5 }}>
            Highest-impact pattern: {top.pattern.replaceAll('_', ' ')} ({top.net_r_impact >= 0 ? '+' : ''}{top.net_r_impact.toFixed(2)}R over {top.trade_count} trade{top.trade_count === 1 ? '' : 's'})
          </div>
          <div className="dim" style={{ fontSize: 12, marginTop: 4, lineHeight: 1.6 }}>{top.note}</div>
        </div>
      ) : (
        <div className="c-buy" style={{ fontSize: 12.5, marginBottom: 14 }}>
          Nothing found is costing you R right now — no single pattern stands out as a problem yet.
        </div>
      )}

      <div style={{ marginBottom: 14 }}>
        <div className="faint" style={{ fontSize: 11, marginBottom: 4 }}>Counter-trend entries (auto-detected)</div>
        <div className="dim" style={{ fontSize: 12.5, lineHeight: 1.6 }}>{ct?.note}</div>
      </div>

      {trend?.length ? (
        <div>
          <div className="faint" style={{ fontSize: 11, marginBottom: 6 }}>Is a tagged habit improving or worsening?</div>
          <div style={{ display: 'grid', gap: 6 }}>
            {trend.map((t) => (
              <div key={t.tag} style={{ display: 'flex', gap: 8, alignItems: 'baseline', fontSize: 12 }}>
                <span style={{ fontWeight: 650, minWidth: 130 }}>{t.tag.replaceAll('_', ' ')}</span>
                <span className="faint">{t.total_trades} trade(s)</span>
                {t.trend ? (
                  <span className={TREND_TONE[t.trend] || 'dim'} style={{ textTransform: 'capitalize' }}>
                    {t.trend} (recent {t.recent_avg_r >= 0 ? '+' : ''}{t.recent_avg_r.toFixed(2)}R vs. prior {t.prior_avg_r >= 0 ? '+' : ''}{t.prior_avg_r.toFixed(2)}R)
                  </span>
                ) : (
                  <span className="faint">not enough history yet to compare</span>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </GlassCard>
  )
}

export default function Analytics() {
  const summary = useQuery('analytics:summary', api.analyticsSummary, { ttl: 60_000 })
  const equity = useQuery('analytics:equity', api.analyticsEquity, { ttl: 60_000 })
  const calendar = useQuery('analytics:calendar', api.analyticsCalendar, { ttl: 60_000 })
  const distribution = useQuery('analytics:distribution', api.analyticsDistribution, { ttl: 60_000 })
  const breakdown = useQuery('analytics:breakdown', api.analyticsBreakdown, { ttl: 60_000 })
  const coach = useQuery('analytics:coach', api.analyticsCoach, { ttl: 60_000 })

  const s = summary.data

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <h1 style={{ margin: 0, fontSize: 20 }}>Analytics <span className="faint" style={{ fontSize: 12 }}>· all figures in R (multiples of initial risk)</span></h1>

      {!s ? (
        <SkeletonCard lines={2} />
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 10 }}>
          <StatTile label="Win rate" value={s.win_rate == null ? '--' : `${Math.round(s.win_rate * 100)}%`} sub={`${s.closed} closed`} />
          <StatTile label="Net R" value={s.net_r == null ? '--' : `${s.net_r > 0 ? '+' : ''}${s.net_r.toFixed(1)}`} tone={s.net_r > 0 ? 'buy' : s.net_r < 0 ? 'sell' : undefined} delay={0.03} />
          <StatTile label="Profit factor" value={num(s.profit_factor)} delay={0.06} />
          <StatTile label="Avg R" value={num(s.avg_r)} delay={0.09} />
          <StatTile label="Max drawdown" value={s.max_drawdown_r == null ? '--' : `${s.max_drawdown_r.toFixed(1)}R`} tone={s.max_drawdown_r < 0 ? 'sell' : undefined} delay={0.12} />
          <StatTile label="Sharpe / trade" value={s.sharpe_per_trade ?? '--'} sub={s.sharpe_per_trade == null ? 'needs ≥20 closed' : 'not annualized'} delay={0.15} />
          <StatTile label="Best streak" value={s.max_win_streak} sub={`worst: ${s.max_loss_streak} losses`} delay={0.18} />
        </div>
      )}

      <GlassCard>
        <div className="label" style={{ marginBottom: 10 }}>Equity curve (cumulative R)</div>
        {equity.data ? <EquityCurve curve={equity.data.curve} /> : <SkeletonCard lines={3} />}
      </GlassCard>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <GlassCard>
          <div className="label" style={{ marginBottom: 10 }}>R distribution</div>
          <Distribution bins={distribution.data?.bins} />
        </GlassCard>
        <GlassCard>
          <div className="label" style={{ marginBottom: 10 }}>Daily calendar (net R by day)</div>
          <CalendarHeat days={calendar.data?.days} />
        </GlassCard>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
        <BreakdownTable title="By ticker" rows={breakdown.data?.by_ticker} keyLabel="ticker" />
        <BreakdownTable title="By rule condition" rows={breakdown.data?.by_rule_condition} keyLabel="condition" />
        <BreakdownTable title="Mistake analysis" rows={breakdown.data?.by_mistake_tag} keyLabel="mistake" />
      </div>

      <CoachSection coach={coach.data} />
    </div>
  )
}
