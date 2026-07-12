// pages/Journal.jsx -- the paper-trade journal: open positions with their
// management events, closed history with realized R, and the review drawer
// where outcomes get journaled (notes, mistake tags, emotion, rating).

import { useState } from 'react'
import { api } from '../lib/api'
import { invalidate, useQuery } from '../lib/query'
import { EmptyState, GlassCard, SkeletonCard, Tag, VerdictTag } from '../ui/primitives'

const num = (v, d = 2) => (v == null ? '--' : Number(v).toFixed(d))
const THESIS_TONE = { improving: 'c-buy', weakening: 'c-wait', unchanged: 'dim', unknown: 'faint' }

function NotesEditor({ tradeId, onSaved }) {
  const config = useQuery('config', api.config, { ttl: 600_000 })
  const [note, setNote] = useState('')
  const [tags, setTags] = useState([])
  const [emotion, setEmotion] = useState('')
  const [followedPlan, setFollowedPlan] = useState(null)
  const [rating, setRating] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const toggleTag = (t) => setTags((cur) => (cur.includes(t) ? cur.filter((x) => x !== t) : [...cur, t]))

  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      await api.addNote(tradeId, {
        note,
        mistake_tags: tags,
        emotion: emotion || null,
        followed_plan: followedPlan,
        rating: rating || null,
      })
      invalidate(`trade:${tradeId}`)
      invalidate('analytics')
      setNote('')
      setTags([])
      setEmotion('')
      setRating(0)
      setFollowedPlan(null)
      onSaved?.()
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div style={{ display: 'grid', gap: 10 }}>
      <textarea
        className="input"
        rows={3}
        placeholder="What happened? What would you repeat or avoid?"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        style={{ resize: 'vertical', fontFamily: 'var(--font-ui)' }}
      />
      <div>
        <div className="label" style={{ marginBottom: 6 }}>Mistake tags</div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {(config.data?.mistake_tags ?? []).map((t) => (
            <button
              key={t}
              className="btn"
              style={{ padding: '3px 9px', fontSize: 11, ...(tags.includes(t) ? { borderColor: 'var(--sell)', color: 'var(--sell)' } : {}) }}
              onClick={() => toggleTag(t)}
            >
              {t.replaceAll('_', ' ')}
            </button>
          ))}
        </div>
      </div>
      <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
        <select className="input" value={emotion} onChange={(e) => setEmotion(e.target.value)}>
          <option value="">emotion…</option>
          {(config.data?.emotions ?? []).map((e) => (
            <option key={e} value={e}>{e}</option>
          ))}
        </select>
        <div style={{ display: 'flex', gap: 4, alignItems: 'center' }}>
          <span className="faint" style={{ fontSize: 11 }}>followed plan?</span>
          {[true, false].map((v) => (
            <button
              key={String(v)}
              className="btn"
              style={{ padding: '3px 9px', fontSize: 11, ...(followedPlan === v ? { borderColor: 'var(--accent-a)', color: 'var(--accent-a)' } : {}) }}
              onClick={() => setFollowedPlan(v)}
            >
              {v ? 'yes' : 'no'}
            </button>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 2 }}>
          {[1, 2, 3, 4, 5].map((r) => (
            <span key={r} style={{ cursor: 'pointer', color: r <= rating ? 'var(--wait)' : 'var(--text-faint)', fontSize: 16 }} onClick={() => setRating(r)}>
              ★
            </span>
          ))}
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn primary" disabled={busy} onClick={save}>Save review</button>
      </div>
      {error ? <div className="c-sell" style={{ fontSize: 12 }}>{error.message}</div> : null}
    </div>
  )
}

function TradeDrawer({ tradeId, onClose }) {
  const detail = useQuery(`trade:${tradeId}`, () => api.tradeDetail(tradeId), { ttl: 15_000 })
  const t = detail.data
  return (
    <GlassCard style={{ padding: 20 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div className="label">Trade #{tradeId} review</div>
        <div style={{ flex: 1 }} />
        <button className="btn" onClick={onClose}>close</button>
      </div>
      {!t ? (
        <SkeletonCard lines={3} />
      ) : (
        <div style={{ display: 'grid', gap: 14, marginTop: 12 }}>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
            <VerdictTag verdict={t.signal_type} size={11} />
            <span style={{ fontWeight: 650 }}>{t.ticker}</span>
            <span className="mono dim" style={{ fontSize: 12 }}>
              entry {num(t.entry_price)} · stop {num(t.stop_price)} · target {num(t.target_price)}
            </span>
            <Tag tone={t.status === 'HIT_TARGET' ? 'buy' : t.status === 'HIT_STOP' ? 'sell' : 'wait'}>{t.status}</Tag>
            {t.r_multiple != null ? (
              <span className={`mono ${t.r_multiple > 0 ? 'c-buy' : 'c-sell'}`} style={{ fontWeight: 700 }}>
                {t.r_multiple > 0 ? '+' : ''}{t.r_multiple.toFixed(2)}R
              </span>
            ) : null}
          </div>

          {t.thesis_status ? (
            <div>
              <div className="label" style={{ marginBottom: 6 }}>Trade Assistant</div>
              <div className={THESIS_TONE[t.thesis_status.status] || 'dim'} style={{ fontSize: 12.5, lineHeight: 1.6 }}>
                <b style={{ textTransform: 'capitalize' }}>{t.thesis_status.status}:</b> {t.thesis_status.reasons?.[0]}
              </div>
            </div>
          ) : null}

          {t.events?.length ? (
            <div>
              <div className="label" style={{ marginBottom: 6 }}>Timeline</div>
              <div style={{ display: 'grid', gap: 6 }}>
                <div className="dim" style={{ fontSize: 12 }}>• {t.timestamp} — entered ({t.rule_fired})</div>
                {t.events.map((e) => (
                  <div key={e.id} className="dim" style={{ fontSize: 12 }}>• {e.timestamp} — {e.explanation}</div>
                ))}
                {t.outcome_timestamp ? (
                  <div className="dim" style={{ fontSize: 12 }}>• {t.outcome_timestamp} — closed at {num(t.outcome_price)}</div>
                ) : null}
              </div>
            </div>
          ) : null}

          {t.notes?.length ? (
            <div>
              <div className="label" style={{ marginBottom: 6 }}>Past reviews</div>
              {t.notes.map((n) => (
                <div key={n.id} className="dim" style={{ fontSize: 12, marginBottom: 6 }}>
                  {n.note || <span className="faint">(no text)</span>}{' '}
                  {n.mistake_tags.map((tag) => <Tag key={tag} tone="sell">{tag.replaceAll('_', ' ')}</Tag>)}{' '}
                  {n.emotion ? <Tag>{n.emotion}</Tag> : null}
                  {n.rating ? <span className="c-wait"> {'★'.repeat(n.rating)}</span> : null}
                </div>
              ))}
            </div>
          ) : null}

          <NotesEditor tradeId={tradeId} onSaved={detail.refresh} />
        </div>
      )}
    </GlassCard>
  )
}

export default function Journal() {
  const open = useQuery('journal:open', api.openTrades, { ttl: 30_000, refreshMs: 90_000 })
  const history = useQuery('journal:history', api.tradeHistory, { ttl: 30_000 })
  const [selected, setSelected] = useState(null)

  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <h1 style={{ margin: 0, fontSize: 20 }}>Journal</h1>

      <div className="label">Open paper trades</div>
      {!open.data ? (
        <SkeletonCard lines={2} />
      ) : open.data.length === 0 ? (
        <EmptyState title="Nothing open" hint="Signals fired by the rule engine appear here with live stop management." />
      ) : (
        <div style={{ display: 'grid', gap: 8 }}>
          {open.data.map((t) => (
            <GlassCard key={t.id} style={{ padding: 12, display: 'flex', gap: 12, alignItems: 'center', cursor: 'pointer' }} onClick={() => setSelected(t.id)}>
              <VerdictTag verdict={t.signal_type} size={11} />
              <span style={{ fontWeight: 650 }}>{t.ticker}</span>
              <span className="mono dim" style={{ fontSize: 12 }}>
                entry {num(t.entry_price)} · stop {num(t.stop_price)} · target {num(t.target_price)}
              </span>
              <div style={{ flex: 1 }} />
              {t.thesis_status?.status && t.thesis_status.status !== 'unknown' ? (
                <span className={THESIS_TONE[t.thesis_status.status] || 'dim'} style={{ fontSize: 11, textTransform: 'capitalize' }}>
                  {t.thesis_status.status}
                </span>
              ) : null}
              <span className="faint" style={{ fontSize: 11 }}>{t.events?.length || 0} event(s)</span>
            </GlassCard>
          ))}
        </div>
      )}

      {selected ? <TradeDrawer tradeId={selected} onClose={() => setSelected(null)} /> : null}

      <div className="label">History</div>
      {!history.data ? (
        <SkeletonCard lines={4} />
      ) : history.data.length === 0 ? (
        <EmptyState title="No closed trades yet" hint="Run the CLI or keep the dashboard open during market hours; outcomes land here." />
      ) : (
        <GlassCard style={{ padding: 0, overflow: 'hidden' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12.5 }}>
            <thead>
              <tr className="label" style={{ textAlign: 'left' }}>
                {['When', 'Ticker', 'Side', 'Entry', 'Outcome', 'R', ''].map((h) => (
                  <th key={h} style={{ padding: '10px 14px', fontWeight: 600 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {history.data.map((t) => (
                <tr
                  key={t.id}
                  style={{ borderTop: '1px solid var(--border)', cursor: 'pointer' }}
                  onClick={() => setSelected(t.id)}
                >
                  <td className="mono dim" style={{ padding: '9px 14px', fontSize: 11 }}>{t.timestamp?.slice(0, 16)}</td>
                  <td style={{ padding: '9px 14px', fontWeight: 600 }}>{t.ticker}</td>
                  <td style={{ padding: '9px 14px' }}><VerdictTag verdict={t.signal_type} size={10} /></td>
                  <td className="mono" style={{ padding: '9px 14px' }}>{num(t.entry_price)}</td>
                  <td style={{ padding: '9px 14px' }}>
                    <span className={t.status === 'HIT_TARGET' ? 'c-buy' : 'c-sell'} style={{ fontSize: 11, fontWeight: 650 }}>
                      {t.status.replace('HIT_', '').toLowerCase()} @ {num(t.outcome_price)}
                    </span>
                  </td>
                  <td className={`mono ${t.r_multiple > 0 ? 'c-buy' : 'c-sell'}`} style={{ padding: '9px 14px', fontWeight: 700 }}>
                    {t.r_multiple == null ? '--' : `${t.r_multiple > 0 ? '+' : ''}${t.r_multiple.toFixed(2)}R`}
                  </td>
                  <td className="faint" style={{ padding: '9px 14px', fontSize: 11 }}>review →</td>
                </tr>
              ))}
            </tbody>
          </table>
        </GlassCard>
      )}
    </div>
  )
}
