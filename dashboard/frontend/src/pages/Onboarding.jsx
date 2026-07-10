// pages/Onboarding.jsx -- the 8-step animated first-run walkthrough.
// Full-screen glass card over the animated background; each step pairs an
// animated SVG illustration with the honest version of what the app does.
// Completion is persisted in the settings table (durable) and mirrored to
// localStorage (instant boot).

import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { api } from '../lib/api'
import { invalidate } from '../lib/query'

/* ---- step illustrations: small animated SVGs, pure and local ---------- */

const draw = { hidden: { pathLength: 0, opacity: 0 }, show: { pathLength: 1, opacity: 1, transition: { duration: 1.1, ease: 'easeInOut' } } }
const pop = (delay = 0) => ({
  hidden: { scale: 0, opacity: 0 },
  show: { scale: 1, opacity: 1, transition: { delay, type: 'spring', stiffness: 260, damping: 18 } },
})

function Candles({ xs, base = 96, seed = [18, -8, 24, -14, 30, 12, 38] }) {
  return xs.map((x, i) => {
    const up = seed[i % seed.length] >= 0
    const h = 14 + Math.abs(seed[i % seed.length])
    const y = base - (up ? h : 0) - i * 4
    return (
      <motion.g key={x} variants={pop(0.15 + i * 0.09)}>
        <line x1={x} x2={x} y1={y - 8} y2={y + h + 8} stroke={up ? 'var(--buy)' : 'var(--sell)'} strokeWidth="1.6" />
        <rect x={x - 4} y={y} width="8" height={h} rx="1.5" fill={up ? 'var(--buy)' : 'var(--sell)'} />
      </motion.g>
    )
  })
}

function IllustrationFrame({ children }) {
  return (
    <motion.svg viewBox="0 0 260 150" style={{ width: '100%', maxWidth: 340 }} initial="hidden" animate="show">
      {children}
    </motion.svg>
  )
}

const ILLUSTRATIONS = {
  ticker: () => (
    <IllustrationFrame>
      {['RELIANCE', 'TCS', 'HDFCBANK'].map((t, i) => (
        <motion.g key={t} variants={pop(i * 0.15)}>
          <rect x="30" y={22 + i * 38} width="200" height="30" rx="9" fill="rgba(255,255,255,0.05)" stroke={i === 1 ? 'var(--accent-a)' : 'rgba(255,255,255,0.1)'} />
          <text x="46" y={41 + i * 38} fill="var(--text)" fontSize="11" fontWeight="700" fontFamily="var(--font-mono)">{t}</text>
          <text x="214" y={41 + i * 38} fill={i === 0 ? 'var(--buy)' : i === 1 ? 'var(--accent-a)' : 'var(--sell)'} fontSize="10" textAnchor="end" fontFamily="var(--font-mono)">
            {i === 0 ? '+0.8%' : i === 1 ? '● selected' : '-0.4%'}
          </text>
        </motion.g>
      ))}
    </IllustrationFrame>
  ),
  timeframe: () => (
    <IllustrationFrame>
      <Candles xs={[50, 75, 100, 125, 150, 175, 200]} />
      {['5m', '15m', '60m'].map((t, i) => (
        <motion.g key={t} variants={pop(0.6 + i * 0.12)}>
          <rect x={70 + i * 45} y="120" width="38" height="20" rx="6" fill={i === 1 ? 'var(--accent-b)' : 'rgba(255,255,255,0.06)'} />
          <text x={89 + i * 45} y="133" textAnchor="middle" fill={i === 1 ? '#06070c' : 'var(--text-dim)'} fontSize="10" fontWeight="700">{t}</text>
        </motion.g>
      ))}
    </IllustrationFrame>
  ),
  analysis: () => (
    <IllustrationFrame>
      {['fetch', 'indicators', 'structure', 'rules', 'explain'].map((s, i) => (
        <motion.g key={s} variants={pop(i * 0.16)}>
          <rect x={12 + i * 49} y="58" width="44" height="26" rx="7" fill="rgba(255,255,255,0.05)" stroke="rgba(255,255,255,0.12)" />
          <text x={34 + i * 49} y="74" textAnchor="middle" fill="var(--text-dim)" fontSize="8">{s}</text>
          {i < 4 ? <motion.path d={`M ${58 + i * 49} 71 h 2`} stroke="var(--accent-a)" strokeWidth="2" variants={draw} /> : null}
        </motion.g>
      ))}
      <motion.text variants={pop(0.9)} x="130" y="115" textAnchor="middle" fill="var(--text-faint)" fontSize="9">
        every step is computed — nothing is invented
      </motion.text>
    </IllustrationFrame>
  ),
  confidence: () => (
    <IllustrationFrame>
      <path d="M 70 110 A 60 60 0 0 1 190 110" fill="none" stroke="rgba(255,255,255,0.1)" strokeWidth="10" strokeLinecap="round" />
      <motion.path d="M 70 110 A 60 60 0 0 1 172 66" fill="none" stroke="var(--buy)" strokeWidth="10" strokeLinecap="round" variants={draw} />
      <motion.text variants={pop(0.8)} x="130" y="102" textAnchor="middle" fill="var(--text)" fontSize="22" fontWeight="800" fontFamily="var(--font-mono)">72%</motion.text>
      <motion.text variants={pop(1)} x="130" y="126" textAnchor="middle" fill="var(--text-faint)" fontSize="9">
        evidence agreement — NOT probability of profit
      </motion.text>
    </IllustrationFrame>
  ),
  stop: () => (
    <IllustrationFrame>
      <Candles xs={[40, 65, 90, 115, 140]} />
      {[['ATR stop', 118, 'var(--sell)'], ['swing stop', 130, 'var(--wait)'], ['support stop', 142, 'var(--accent-a)']].map(([label, y, color], i) => (
        <motion.g key={label} variants={pop(0.5 + i * 0.15)}>
          <line x1="30" x2="230" y1={y} y2={y} stroke={color} strokeWidth="1.4" strokeDasharray="5 4" />
          <text x="234" y={Number(y) + 3} fill={color} fontSize="8">{label}</text>
        </motion.g>
      ))}
    </IllustrationFrame>
  ),
  risk: () => (
    <IllustrationFrame>
      <motion.g variants={pop(0.1)}>
        <rect x="40" y="30" width="180" height="26" rx="7" fill="rgba(255,255,255,0.05)" stroke="rgba(255,255,255,0.12)" />
        <text x="52" y="47" fill="var(--text-dim)" fontSize="10" fontFamily="var(--font-mono)">capital 100,000 × risk 1%</text>
      </motion.g>
      <motion.path d="M 130 60 v 18" stroke="var(--accent-a)" strokeWidth="2" variants={draw} />
      <motion.g variants={pop(0.5)}>
        <rect x="55" y="82" width="150" height="26" rx="7" fill="rgba(255,255,255,0.05)" stroke="rgba(255,255,255,0.12)" />
        <text x="67" y="99" fill="var(--text-dim)" fontSize="10" fontFamily="var(--font-mono)">÷ stop distance 5.00</text>
      </motion.g>
      <motion.path d="M 130 112 v 12" stroke="var(--accent-a)" strokeWidth="2" variants={draw} />
      <motion.text variants={pop(0.9)} x="130" y="140" textAnchor="middle" fill="var(--buy)" fontSize="13" fontWeight="800" fontFamily="var(--font-mono)">
        = 200 shares
      </motion.text>
    </IllustrationFrame>
  ),
  track: () => (
    <IllustrationFrame>
      <motion.path d="M 30 110 L 70 95 L 100 102 L 140 70 L 180 78 L 230 45" fill="none" stroke="var(--buy)" strokeWidth="2.5" strokeLinejoin="round" variants={draw} />
      <motion.g variants={pop(0.7)}>
        <line x1="30" x2="230" y1="95" y2="95" stroke="var(--text-dim)" strokeWidth="1.2" strokeDasharray="5 4" />
        <text x="234" y="98" fill="var(--text-dim)" fontSize="8">breakeven</text>
      </motion.g>
      <motion.g variants={pop(1)}>
        <circle cx="140" cy="70" r="5" fill="var(--wait)" />
        <text x="140" y="58" textAnchor="middle" fill="var(--wait)" fontSize="8">scale out 50%</text>
      </motion.g>
    </IllustrationFrame>
  ),
  journal: () => (
    <IllustrationFrame>
      {[['+2.0R', 'var(--buy)'], ['-1.0R', 'var(--sell)'], ['+1.5R', 'var(--buy)']].map(([r, color], i) => (
        <motion.g key={r} variants={pop(i * 0.15)}>
          <rect x="30" y={24 + i * 34} width="200" height="26" rx="7" fill="rgba(255,255,255,0.05)" stroke="rgba(255,255,255,0.1)" />
          <text x="44" y={41 + i * 34} fill="var(--text-dim)" fontSize="9" fontFamily="var(--font-mono)">trade #{i + 1}</text>
          <text x="216" y={41 + i * 34} textAnchor="end" fill={color} fontSize="10" fontWeight="700" fontFamily="var(--font-mono)">{r}</text>
        </motion.g>
      ))}
      <motion.text variants={pop(0.7)} x="130" y="140" textAnchor="middle" fill="var(--text-faint)" fontSize="9">
        tag mistakes → analytics turn them into feedback
      </motion.text>
    </IllustrationFrame>
  ),
}

/* ---- step content ------------------------------------------------------- */

const STEPS = [
  {
    key: 'ticker',
    title: 'Select a ticker',
    body: 'Your watchlist holds the NSE stocks you follow (SYMBOL.NS). NIFTY rides along as market backdrop — it never gets signals because an index has no traded volume to verify a move with.',
  },
  {
    key: 'timeframe',
    title: 'Choose a timeframe',
    body: 'Analysis runs on 15-minute candles — enough history under yfinance\'s free limits for every indicator, fast enough to matter intraday. Other intervals are available on the chart for context.',
  },
  {
    key: 'analysis',
    title: 'Run the analysis',
    body: 'Fetch → 30+ indicators → market structure → patterns → an explicit rule engine. The AI layer only interprets computed numbers; a sentence physically cannot exist here without its data.',
  },
  {
    key: 'confidence',
    title: 'Read the confidence',
    body: 'Confidence is how much of the evidence agrees — momentum, trend, volume, structure, patterns, each family capped so correlated indicators can\'t pile on. It is never a probability of profit.',
  },
  {
    key: 'stop',
    title: 'Review the stop loss',
    body: 'Four stop candidates are computed — ATR, last swing, support, slow EMA — and the recommended one is the tightest that still sits beyond normal noise. Every candidate explains its reasoning.',
  },
  {
    key: 'risk',
    title: 'Review the risk',
    body: 'Position size falls out of your capital and risk-per-trade — it is never chosen directly. Daily-loss and open-exposure guards tell you when the disciplined action is to stop.',
  },
  {
    key: 'track',
    title: 'Track the trade',
    body: 'Fired signals become paper trades in the journal. Candle by candle the trade manager moves stops to breakeven, recommends scale-outs, and closes on stop or target — every action explained.',
  },
  {
    key: 'journal',
    title: 'Journal the outcome',
    body: 'Review each closed trade: notes, mistake tags, emotion, discipline rating. Analytics aggregate them — in R, honestly — so the journal becomes feedback, not a diary.',
  },
]

export default function Onboarding() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const last = step === STEPS.length - 1

  const finish = useCallback(async () => {
    try {
      await api.updateSettings({ onboarding_complete: true })
    } catch {
      /* even if the write fails, don't trap the user in onboarding */
    }
    localStorage.setItem('tp_onboarded', '1')
    invalidate('settings')
    navigate('/', { replace: true })
  }, [navigate])

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'ArrowRight') setStep((s) => Math.min(s + 1, STEPS.length - 1))
      if (e.key === 'ArrowLeft') setStep((s) => Math.max(s - 1, 0))
      if (e.key === 'Enter' && last) finish()
      if (e.key === 'Escape') finish()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [last, finish])

  const current = STEPS[step]
  const Illustration = ILLUSTRATIONS[current.key]

  return (
    <div style={{ position: 'relative', zIndex: 1, height: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
      <motion.div
        className="glass"
        style={{ width: 'min(680px, 94vw)', padding: 36, textAlign: 'center' }}
        initial={{ opacity: 0, scale: 0.96 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      >
        <div className="label" style={{ letterSpacing: '0.2em' }}>TRADERPILOT AI</div>

        {/* Keyed remount (no AnimatePresence exit phase): each step slides in
            fresh and the old one unmounts instantly -- an exit handshake can
            wedge if the user jumps steps mid-way through the illustration's
            staggered spring animations. */}
        <motion.div
          key={current.key}
          initial={{ opacity: 0, x: 32 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
        >
            <div style={{ display: 'grid', placeItems: 'center', minHeight: 170, marginTop: 18 }}>
              <Illustration />
            </div>
            <div className="faint mono" style={{ fontSize: 11, marginTop: 8 }}>
              step {step + 1} of {STEPS.length}
            </div>
            <h2 style={{ margin: '8px 0 0', fontSize: 22 }}>{current.title}</h2>
            <p className="dim" style={{ fontSize: 13.5, lineHeight: 1.7, maxWidth: 520, margin: '12px auto 0' }}>
              {current.body}
            </p>
        </motion.div>

        <div style={{ display: 'flex', gap: 6, justifyContent: 'center', margin: '24px 0' }}>
          {STEPS.map((s, i) => (
            <button
              key={s.key}
              onClick={() => setStep(i)}
              aria-label={`go to step ${i + 1}`}
              style={{
                width: i === step ? 26 : 8,
                height: 8,
                borderRadius: 999,
                border: 'none',
                cursor: 'pointer',
                background: i === step ? 'var(--accent-grad)' : 'rgba(255,255,255,0.15)',
                transition: 'width 260ms var(--ease)',
              }}
            />
          ))}
        </div>

        <div style={{ display: 'flex', gap: 10, justifyContent: 'center' }}>
          <button className="btn" onClick={finish}>Skip</button>
          {step > 0 ? (
            <button className="btn" onClick={() => setStep(step - 1)}>← Back</button>
          ) : null}
          <button className="btn primary" onClick={() => (last ? finish() : setStep(step + 1))}>
            {last ? 'Start trading analysis →' : 'Next →'}
          </button>
        </div>

        {last ? (
          <p className="faint" style={{ fontSize: 11, marginTop: 20, lineHeight: 1.6 }}>
            Paper analysis only. Free data, delayed ~15-20 minutes. TraderPilot AI never executes trades and never
            guarantees or predicts profits. Not financial advice.
          </p>
        ) : null}
      </motion.div>
    </div>
  )
}
