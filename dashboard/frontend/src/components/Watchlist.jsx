// Status color always ships with an icon + label, never color alone (a
// colorblind or low-vision reader shouldn't have to distinguish green from
// red to know whether this is a buy).
function SignalBadge({ signal, isIndex }) {
  if (isIndex) return <span className="badge badge-neutral">IDX</span>
  if (!signal) return <span className="badge badge-neutral">&hellip;</span>
  if (signal === 'BUY') return <span className="badge badge-buy">&#9650; BUY</span>
  if (signal === 'SELL') return <span className="badge badge-sell">&#9660; SELL</span>
  return <span className="badge badge-wait">&#9679; WAIT</span>
}

function WatchlistRow({ ticker, label, snapshot, selected, onSelect, isIndex = false }) {
  const price = snapshot?.current_price
  const signal = snapshot?.rule_result?.signal ?? null

  return (
    <button
      type="button"
      className={`watchlist-item${selected ? ' is-selected' : ''}`}
      onClick={() => onSelect(ticker)}
    >
      <span>
        <span className="watchlist-ticker">{label ?? ticker}</span>
        <br />
        <span className="watchlist-price">{price != null ? price.toFixed(2) : '--'}</span>
      </span>
      <SignalBadge signal={signal} isIndex={isIndex} />
    </button>
  )
}

export default function Watchlist({ index, tickers, snapshots, selected, onSelect }) {
  return (
    <nav className="watchlist">
      <div className="watchlist-section-label">Index</div>
      <WatchlistRow
        ticker={index}
        label={`${index} (backdrop)`}
        snapshot={snapshots[index]}
        selected={selected === index}
        onSelect={onSelect}
        isIndex
      />

      <div className="watchlist-section-label">Watchlist</div>
      {tickers.map((ticker) => (
        <WatchlistRow
          key={ticker}
          ticker={ticker}
          snapshot={snapshots[ticker]}
          selected={selected === ticker}
          onSelect={onSelect}
        />
      ))}
    </nav>
  )
}
