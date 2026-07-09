// Thin fetch wrappers over the Flask JSON API (dashboard/app.py). No logic
// lives here beyond "call this URL, return the JSON" -- every number and
// every word of explanation text already comes fully formed from the
// backend, which itself only ever calls into pipeline.py / journal/.

async function getJSON(path) {
  const response = await fetch(path)
  if (!response.ok && response.status !== 501) {
    throw new Error(`${path} -> HTTP ${response.status}`)
  }
  return response.json()
}

export function getWatchlist() {
  return getJSON('/api/watchlist')
}

export function getSnapshot(ticker) {
  return getJSON(`/api/snapshot/${encodeURIComponent(ticker)}`)
}

export function getCandles(ticker, sessions = 1) {
  return getJSON(`/api/candles/${encodeURIComponent(ticker)}?sessions=${sessions}`)
}

export function getOpenTrades() {
  return getJSON('/api/journal/open')
}

export function getTradeHistory() {
  return getJSON('/api/journal/history')
}
