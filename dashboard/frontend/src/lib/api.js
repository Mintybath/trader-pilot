// lib/api.js -- thin fetch wrappers over the FastAPI /api/v1 surface.
// No logic beyond "call this URL, return the JSON": every number and every
// word of explanation text arrives fully formed from the backend. Errors
// carry the server's typed envelope ({error: {code, message, retryable}}).

export class ApiError extends Error {
  constructor(path, status, body) {
    const detail = body?.error?.message || `HTTP ${status}`
    super(`${path} -> ${detail}`)
    this.status = status
    this.code = body?.error?.code || 'HTTP_ERROR'
    this.retryable = body?.error?.retryable ?? status >= 500
  }
}

async function request(path, options) {
  const response = await fetch(path, options)
  let body = null
  try {
    body = await response.json()
  } catch {
    /* non-JSON error page should never happen; treated as empty body */
  }
  if (!response.ok) throw new ApiError(path, response.status, body)
  return body
}

const get = (path) => request(path)
const send = (method, path, body) =>
  request(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

const enc = encodeURIComponent

export const api = {
  health: () => get('/api/v1/meta/health'),
  config: () => get('/api/v1/meta/config'),

  watchlist: () => get('/api/v1/watchlist'),
  addTicker: (ticker, note) => send('POST', '/api/v1/watchlist', { ticker, note }),
  removeTicker: (ticker) => request(`/api/v1/watchlist/${enc(ticker)}`, { method: 'DELETE' }),
  reorderWatchlist: (tickers) => send('PATCH', '/api/v1/watchlist/order', { tickers }),
  recentlyViewed: (limit = 20) => get(`/api/v1/watchlist/recent?limit=${limit}`),
  markRecentlyViewed: (ticker) => request(`/api/v1/watchlist/recent/${enc(ticker)}`, { method: 'POST' }),

  searchSymbols: (q, limit = 10) => get(`/api/v1/symbols/search?q=${enc(q)}&limit=${limit}`),

  listWatchlists: () => get('/api/v1/watchlists'),
  createWatchlist: (name) => send('POST', '/api/v1/watchlists', { name }),
  renameWatchlist: (id, name) => send('PATCH', `/api/v1/watchlists/${id}`, { name }),
  deleteWatchlist: (id) => request(`/api/v1/watchlists/${id}`, { method: 'DELETE' }),
  listWatchlistItems: (id) => get(`/api/v1/watchlists/${id}/items`),
  addWatchlistItem: (id, ticker, note) => send('POST', `/api/v1/watchlists/${id}/items`, { ticker, note }),
  removeWatchlistItem: (id, ticker) => request(`/api/v1/watchlists/${id}/items/${enc(ticker)}`, { method: 'DELETE' }),
  reorderWatchlistItems: (id, tickers) => send('PATCH', `/api/v1/watchlists/${id}/order`, { tickers }),
  pinWatchlistItem: (id, ticker, pinned) =>
    send('PATCH', `/api/v1/watchlists/${id}/items/${enc(ticker)}/pin`, { pinned }),

  overview: () => get('/api/v1/market/overview'),
  marketRegime: () => get('/api/v1/market/regime'),
  analysis: (ticker) => get(`/api/v1/analysis/${enc(ticker)}`),
  analysisHistory: (ticker) => get(`/api/v1/analysis/${enc(ticker)}/history`),
  candles: (ticker, { interval = '15m', sessions = 1 } = {}) =>
    get(`/api/v1/candles/${enc(ticker)}?interval=${enc(interval)}&sessions=${sessions}`),

  openTrades: () => get('/api/v1/journal/open'),
  tradeHistory: () => get('/api/v1/journal/history'),
  tradeDetail: (id) => get(`/api/v1/journal/trade/${id}`),
  addNote: (tradeId, note) => send('POST', `/api/v1/journal/trade/${tradeId}/notes`, note),

  analyticsSummary: () => get('/api/v1/analytics/summary'),
  analyticsEquity: () => get('/api/v1/analytics/equity'),
  analyticsCalendar: () => get('/api/v1/analytics/calendar'),
  analyticsDistribution: () => get('/api/v1/analytics/distribution'),
  analyticsBreakdown: () => get('/api/v1/analytics/breakdown'),
  analyticsCoach: () => get('/api/v1/analytics/coach'),

  scannerDashboard: () => get('/api/v1/scanner/dashboard'),
  scannerFilters: () => get('/api/v1/scanner/filters'),
  scannerScan: (mode, filters = []) => {
    const qs = filters.map((f) => `filters=${enc(f)}`).join('&')
    return get(`/api/v1/scanner/${mode}${qs ? `?${qs}` : ''}`)
  },
  scannerDetail: (ticker, mode = 'intraday') => get(`/api/v1/scanner/${enc(ticker)}?mode=${enc(mode)}`),
  scannerUniverse: () => get('/api/v1/scanner/universe'),
  addToScannerUniverse: (ticker) => request(`/api/v1/scanner/universe/${enc(ticker)}`, { method: 'POST' }),
  removeFromScannerUniverse: (ticker) => request(`/api/v1/scanner/universe/${enc(ticker)}`, { method: 'DELETE' }),

  positionSize: (body) => send('POST', '/api/v1/risk/position-size', body),
  riskStatus: () => get('/api/v1/risk/status'),

  settings: () => get('/api/v1/settings'),
  updateSettings: (updates) => send('PUT', '/api/v1/settings', updates),
}
