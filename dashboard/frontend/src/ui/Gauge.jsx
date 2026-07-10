// ui/Gauge.jsx -- the confidence gauge: an SVG arc that animates to the
// confidence percentage. Always captioned "evidence agreement", never
// "probability" -- the honesty rule is part of the component.

import { motion } from 'framer-motion'

const TONE = { high: 'var(--buy)', moderate: 'var(--wait)', low: 'var(--text-dim)' }

export default function Gauge({ value = 0, band = 'low', size = 132 }) {
  const radius = 54
  const circumference = Math.PI * radius // half circle
  const filled = (Math.max(0, Math.min(100, value)) / 100) * circumference
  const color = TONE[band] || TONE.low

  return (
    <div style={{ width: size, textAlign: 'center' }}>
      <svg viewBox="0 0 128 74" width={size}>
        <path d="M 10 64 A 54 54 0 0 1 118 64" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="9" strokeLinecap="round" />
        <motion.path
          d="M 10 64 A 54 54 0 0 1 118 64"
          fill="none"
          stroke={color}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: circumference - filled }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
          style={{ filter: `drop-shadow(0 0 6px ${color})` }}
        />
        <text x="64" y="56" textAnchor="middle" fill="var(--text)" fontSize="24" fontWeight="700" fontFamily="var(--font-mono)">
          {Math.round(value)}%
        </text>
        <text x="64" y="71" textAnchor="middle" fill="var(--text-faint)" fontSize="8" letterSpacing="0.08em">
          EVIDENCE AGREEMENT
        </text>
      </svg>
    </div>
  )
}
