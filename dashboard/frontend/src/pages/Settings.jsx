// pages/Settings.jsx -- capital & risk parameters (stored locally in the
// settings table, validated against the backend whitelist), refresh
// cadence, and the option to replay onboarding.

import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { invalidate, useQuery } from '../lib/query'
import { ErrorState, GlassCard, SkeletonCard } from '../ui/primitives'

function Field({ label, hint, children }) {
  return (
    <div style={{ display: 'grid', gap: 4 }}>
      <div className="label">{label}</div>
      {children}
      {hint ? <div className="faint" style={{ fontSize: 11 }}>{hint}</div> : null}
    </div>
  )
}

export default function Settings() {
  const navigate = useNavigate()
  const settings = useQuery('settings', api.settings, { ttl: 30_000 })
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    if (settings.data && !draft) setDraft(settings.data)
  }, [settings.data, draft])

  if (!draft) return settings.error ? <ErrorState error={settings.error} onRetry={settings.refresh} /> : <SkeletonCard lines={5} />

  const save = async () => {
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      await api.updateSettings({
        capital: Number(draft.capital),
        risk_pct_per_trade: Number(draft.risk_pct_per_trade),
        max_daily_loss_pct: Number(draft.max_daily_loss_pct),
        max_open_trades: Number(draft.max_open_trades),
        refresh_seconds: Number(draft.refresh_seconds),
      })
      invalidate('settings')
      invalidate('risk')
      setSaved(true)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  const replayOnboarding = async () => {
    await api.updateSettings({ onboarding_complete: false })
    localStorage.removeItem('tp_onboarded')
    invalidate('settings')
    navigate('/onboarding')
  }

  const set = (key) => (e) => setDraft({ ...draft, [key]: e.target.value })

  return (
    <div style={{ display: 'grid', gap: 16, maxWidth: 640 }}>
      <h1 style={{ margin: 0, fontSize: 20 }}>Settings</h1>

      <GlassCard style={{ display: 'grid', gap: 16 }}>
        <div className="label">Capital & risk — used by the position sizer and risk guards</div>
        <Field label="Paper capital" hint="What the calculators size against. Paper only — nothing is ever traded.">
          <input className="input" type="number" value={draft.capital} onChange={set('capital')} />
        </Field>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
          <Field label="Risk per trade" hint="Fraction of capital, e.g. 0.01 = 1%. Max 0.05.">
            <input className="input" type="number" step="0.001" value={draft.risk_pct_per_trade} onChange={set('risk_pct_per_trade')} />
          </Field>
          <Field label="Max daily loss" hint="e.g. 0.03 = stop for the day at -3%.">
            <input className="input" type="number" step="0.005" value={draft.max_daily_loss_pct} onChange={set('max_daily_loss_pct')} />
          </Field>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
          <Field label="Max open trades">
            <input className="input" type="number" value={draft.max_open_trades} onChange={set('max_open_trades')} />
          </Field>
          <Field label="Refresh cadence (seconds)" hint="UI polling floor is 15s; the server still fetches yfinance at most once per minute per ticker.">
            <input className="input" type="number" value={draft.refresh_seconds} onChange={set('refresh_seconds')} />
          </Field>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <button className="btn primary" disabled={busy} onClick={save}>Save settings</button>
          {saved ? <span className="c-buy" style={{ fontSize: 12 }}>✓ saved</span> : null}
        </div>
        {error ? <div className="c-sell" style={{ fontSize: 12 }}>{error.message}</div> : null}
      </GlassCard>

      <GlassCard style={{ display: 'grid', gap: 10 }}>
        <div className="label">Onboarding</div>
        <div className="dim" style={{ fontSize: 12 }}>Replay the 8-step introduction at any time.</div>
        <div>
          <button className="btn" onClick={replayOnboarding}>Replay onboarding</button>
        </div>
      </GlassCard>

      <GlassCard style={{ display: 'grid', gap: 8 }}>
        <div className="label">Privacy</div>
        <div className="dim" style={{ fontSize: 12, lineHeight: 1.6 }}>
          Everything runs on 127.0.0.1. The only outbound traffic is the yfinance market-data pull. No telemetry,
          no tracking, no accounts, no API keys. Your journal and settings live in <span className="mono">storage/journal.db</span> on
          this machine.
        </div>
      </GlassCard>
    </div>
  )
}
