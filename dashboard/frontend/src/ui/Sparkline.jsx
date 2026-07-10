// ui/Sparkline.jsx -- a tiny inline SVG price line with gradient fill.

export default function Sparkline({ values = [], width = 110, height = 30, tone }) {
  if (!values || values.length < 2) return <span className="faint">--</span>

  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || 1
  const points = values.map((v, i) => [
    (i / (values.length - 1)) * (width - 2) + 1,
    height - 3 - ((v - min) / span) * (height - 6),
  ])
  const d = points.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const rising = values[values.length - 1] >= values[0]
  const color = tone || (rising ? 'var(--buy)' : 'var(--sell)')
  const id = `sp${Math.abs(values.length * 7919 + Math.round(values[0] * 100))}`

  return (
    <svg width={width} height={height} aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.25" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={`${d} L${width - 1},${height} L1,${height} Z`} fill={`url(#${id})`} stroke="none" />
      <path d={d} fill="none" stroke={color} strokeWidth="1.6" strokeLinejoin="round" />
    </svg>
  )
}
