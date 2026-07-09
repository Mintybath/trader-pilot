function Stepper({ events }) {
  const hasBreakeven = events.some((e) => e.event_type === 'MOVE_STOP_TO_BREAKEVEN')
  const hasScaleOut = events.some((e) => e.event_type === 'SCALE_OUT')

  const steps = [
    { key: 'entry', label: 'Entry', done: true },
    { key: 'breakeven', label: 'Breakeven', done: hasBreakeven },
    { key: 'scaleout', label: 'Scale-out', done: hasScaleOut },
  ]

  return (
    <div className="stepper">
      {steps.map((step, i) => (
        <span key={step.key} style={{ display: 'flex', alignItems: 'center' }}>
          <span className={`stepper-step${step.done ? ' is-done' : ''}`}>
            <span className="stepper-dot" />
            {step.label}
          </span>
          {i < steps.length - 1 && (
            <span className={`stepper-connector${steps[i + 1].done ? ' is-done' : ''}`} />
          )}
        </span>
      ))}
    </div>
  )
}

function TradeCard({ trade }) {
  return (
    <div className="trade-card">
      <div className="trade-card-header">
        <span className="trade-card-ticker">{trade.ticker}</span>
        <span className={`badge ${trade.signal_type === 'BUY' ? 'badge-buy' : 'badge-sell'}`}>
          {trade.signal_type}
        </span>
      </div>
      <div className="trade-card-prices">
        <span>
          <span className="label">entry</span>
          {trade.entry_price.toFixed(2)}
        </span>
        <span>
          <span className="label">stop</span>
          {trade.stop_price.toFixed(2)}
        </span>
        <span>
          <span className="label">target</span>
          {trade.target_price.toFixed(2)}
        </span>
      </div>
      <Stepper events={trade.events} />
    </div>
  )
}

export default function OpenTrades({ trades }) {
  return (
    <section className="panel">
      <div className="panel-title">Open paper trades</div>
      {trades.length === 0 ? (
        <p className="panel-empty">No open trades.</p>
      ) : (
        trades.map((trade) => <TradeCard key={trade.id} trade={trade} />)
      )}
    </section>
  )
}
