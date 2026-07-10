// ui/FilterBar.jsx -- composable strategy-filter chips. Selected filters
// combine with AND semantics (server/scanner/filters.py), matching the
// spec's "Intraday * High Volume * Breakout" example. Purely controlled --
// the parent owns the selected set and decides when to re-query.

export default function FilterBar({ available, selected, onToggle }) {
  if (!available?.length) return null
  return (
    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
      {available.map((f) => {
        const active = selected.has(f)
        return (
          <button
            key={f}
            className="btn"
            onClick={() => onToggle(f)}
            style={{
              padding: '5px 12px',
              fontSize: 11,
              ...(active ? { background: 'var(--accent-grad)', color: '#06070c', border: 'none' } : {}),
            }}
          >
            {f}
          </button>
        )
      })}
    </div>
  )
}
