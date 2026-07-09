const BADGE_BY_SIGNAL = {
  BUY: { className: 'badge-buy', label: '▲ BUY' },
  SELL: { className: 'badge-sell', label: '▼ SELL' },
  WAIT: { className: 'badge-wait', label: '● WAIT' },
}

export default function SignalPanel({ snapshot }) {
  if (!snapshot) {
    return (
      <section className="signal-panel">
        <p className="signal-panel-empty">Loading&hellip;</p>
      </section>
    )
  }

  if (snapshot.error) {
    return (
      <section className="signal-panel">
        <div className="signal-panel-header">
          <span className="signal-panel-ticker">{snapshot.ticker}</span>
          <span className="badge badge-critical">ERROR</span>
        </div>
        <p className="signal-panel-empty">{snapshot.error}</p>
      </section>
    )
  }

  // The index ticker has price/trend but no rule_result (see
  // pipeline.get_index_snapshot -- indices have no traded volume, so
  // there's nothing honest to evaluate the BUY/SELL rules against).
  const signal = snapshot.rule_result?.signal
  const badge = signal ? BADGE_BY_SIGNAL[signal] : null

  return (
    <section className="signal-panel">
      <div className="signal-panel-header">
        <span className="signal-panel-ticker">{snapshot.ticker}</span>
        {badge && <span className={`badge ${badge.className}`}>{badge.label}</span>}
        <span className="signal-panel-price">{snapshot.current_price?.toFixed(2)}</span>
      </div>

      {snapshot.explanation ? (
        <pre className="signal-panel-explanation">{snapshot.explanation}</pre>
      ) : (
        <p className="signal-panel-empty">
          Market-backdrop only -- this index has no traded volume, so it never gets a
          BUY/SELL signal (see the watchlist tickers for signals).
        </p>
      )}

      {snapshot.newly_logged && snapshot.stop_target && (
        <p className="signal-panel-empty">
          Logged to paper trade journal: entry {snapshot.current_price?.toFixed(2)}, stop{' '}
          {snapshot.stop_target.stop?.toFixed(2)}, target {snapshot.stop_target.target?.toFixed(2)}.{' '}
          {snapshot.stop_target.note}
        </p>
      )}
      {snapshot.already_logged && (
        <p className="signal-panel-empty">
          (Already logged this candle&rsquo;s signal in an earlier run &mdash; not duplicating.)
        </p>
      )}
    </section>
  )
}
