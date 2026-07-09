import { useCallback, useEffect, useState } from 'react'
import {
  getCandles,
  getOpenTrades,
  getSnapshot,
  getTradeHistory,
  getWatchlist,
} from './api'
import Watchlist from './components/Watchlist'
import SignalPanel from './components/SignalPanel'
import PriceChart from './components/PriceChart'
import OpenTrades from './components/OpenTrades'
import TradeHistory from './components/TradeHistory'
import './styles/terminal.css'

// Frontend polls this local Flask server frequently (cheap -- same
// machine), but dashboard/cache.py throttles the actual yfinance pulls
// behind it to DASHBOARD_REFRESH_SECONDS (60s by default) -- so this
// interval controls how often the UI *checks*, not how often Yahoo
// actually gets hit.
const POLL_INTERVAL_MS = 20_000

export default function App() {
  const [watchlist, setWatchlist] = useState(null)
  const [selectedTicker, setSelectedTicker] = useState(null)
  const [snapshots, setSnapshots] = useState({})
  const [candles, setCandles] = useState(null)
  const [openTrades, setOpenTrades] = useState([])
  const [history, setHistory] = useState([])
  const [error, setError] = useState(null)

  // Load the watchlist once, pick an initial selection.
  useEffect(() => {
    getWatchlist()
      .then((data) => {
        setWatchlist(data)
        setSelectedTicker(data.tickers[0] ?? data.index)
      })
      .catch((e) => setError(e.message))
  }, [])

  const refreshSnapshots = useCallback(async (list) => {
    const allTickers = [list.index, ...list.tickers]
    const results = await Promise.all(
      allTickers.map((ticker) =>
        getSnapshot(ticker)
          .then((snap) => [ticker, snap])
          .catch((e) => [ticker, { ticker, error: e.message }]),
      ),
    )
    setSnapshots(Object.fromEntries(results))
  }, [])

  const refreshJournal = useCallback(async () => {
    const [open, closed] = await Promise.all([getOpenTrades(), getTradeHistory()])
    setOpenTrades(open)
    setHistory(closed)
  }, [])

  const refreshCandles = useCallback(async (ticker) => {
    if (!ticker) return
    try {
      const data = await getCandles(ticker)
      setCandles(data)
    } catch (e) {
      setError(e.message)
    }
  }, [])

  // Poll everything on an interval once we know the watchlist.
  useEffect(() => {
    if (!watchlist) return

    const tick = () => {
      refreshSnapshots(watchlist).catch((e) => setError(e.message))
      refreshJournal().catch((e) => setError(e.message))
    }

    tick()
    const id = setInterval(tick, POLL_INTERVAL_MS)
    return () => clearInterval(id)
  }, [watchlist, refreshSnapshots, refreshJournal])

  // Refresh candles whenever the selected ticker changes, and on the same
  // poll cadence as everything else.
  useEffect(() => {
    if (!selectedTicker) return
    refreshCandles(selectedTicker)
    const id = setInterval(() => refreshCandles(selectedTicker), POLL_INTERVAL_MS)
    return () => clearInterval(id)
  }, [selectedTicker, refreshCandles])

  if (error) {
    return <div className="app-error">Connection error: {error}</div>
  }

  if (!watchlist) {
    return <div className="app-loading">Connecting to Trader Pilot backend&hellip;</div>
  }

  const selectedSnapshot = selectedTicker ? snapshots[selectedTicker] : null
  const openTradeForSelected = openTrades.find((t) => t.ticker === selectedTicker) ?? null

  return (
    <div className="app-shell">
      <header className="app-header">
        <span className="app-title">TRADER PILOT</span>
        <span className="app-subtitle">paper-only &middot; delayed data &middot; not financial advice</span>
      </header>

      <div className="app-body">
        <Watchlist
          index={watchlist.index}
          tickers={watchlist.tickers}
          snapshots={snapshots}
          selected={selectedTicker}
          onSelect={setSelectedTicker}
        />

        <main className="app-main">
          <PriceChart candles={candles} openTrade={openTradeForSelected} />
          <SignalPanel snapshot={selectedSnapshot} />
          <div className="app-journal-row">
            <OpenTrades trades={openTrades} />
            <TradeHistory trades={history} />
          </div>
        </main>
      </div>
    </div>
  )
}
