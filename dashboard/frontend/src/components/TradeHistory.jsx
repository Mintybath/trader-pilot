function outcomeBadge(status) {
  if (status === 'HIT_TARGET') return <span className="badge badge-buy">TARGET</span>
  if (status === 'HIT_STOP') return <span className="badge badge-sell">STOP</span>
  return <span className="badge badge-neutral">{status}</span>
}

function formatR(r) {
  if (r == null) return '--'
  const sign = r > 0 ? '+' : ''
  return `${sign}${r.toFixed(2)}R`
}

export default function TradeHistory({ trades }) {
  return (
    <section className="panel">
      <div className="panel-title">Trade history</div>
      {trades.length === 0 ? (
        <p className="panel-empty">No closed trades yet.</p>
      ) : (
        <table className="history-table">
          <thead>
            <tr>
              <th>Ticker</th>
              <th>Side</th>
              <th>Entry</th>
              <th>Outcome</th>
              <th>R</th>
            </tr>
          </thead>
          <tbody>
            {trades.map((trade) => (
              <tr key={trade.id}>
                <td>{trade.ticker}</td>
                <td>{trade.signal_type}</td>
                <td>{trade.entry_price.toFixed(2)}</td>
                <td>{outcomeBadge(trade.status)}</td>
                <td className={trade.r_multiple > 0 ? 'positive' : trade.r_multiple < 0 ? 'negative' : ''}>
                  {formatR(trade.r_multiple)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
