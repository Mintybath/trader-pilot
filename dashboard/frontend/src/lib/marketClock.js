// lib/marketClock.js -- NSE trading-session math, mirroring
// market_data/session.py's rules exactly (09:15-15:30 IST, Mon-Fri, no
// holiday calendar -- see that module's docstring for why the holiday gap
// is a stated limitation, not an oversight). This is the ONE place NSE
// hours live in the frontend; Shell.jsx's status pill and TradeAnalysis's
// refresh scheduling both read from here instead of each guessing.

const MARKET_OPEN_MIN = 9 * 60 + 15 // 09:15
const MARKET_CLOSE_MIN = 15 * 60 + 30 // 15:30
const INTERVAL_MINUTES = { '1m': 1, '5m': 5, '15m': 15, '30m': 30, '60m': 60, '1h': 60 }

function toIstParts(date) {
  const ist = new Date(date.toLocaleString('en-US', { timeZone: 'Asia/Kolkata' }))
  return { ist, minutesOfDay: ist.getHours() * 60 + ist.getMinutes(), weekday: ist.getDay() }
}

export function isMarketOpen(date = new Date()) {
  const { minutesOfDay, weekday } = toIstParts(date)
  const isWeekday = weekday >= 1 && weekday <= 5
  return isWeekday && minutesOfDay >= MARKET_OPEN_MIN && minutesOfDay <= MARKET_CLOSE_MIN
}

function isTradingDay(date) {
  const { weekday } = toIstParts(date)
  return weekday >= 1 && weekday <= 5
}

function sessionBounds(date) {
  const { ist } = toIstParts(date)
  const open = new Date(ist)
  open.setHours(9, 15, 0, 0)
  const close = new Date(ist)
  close.setHours(15, 30, 0, 0)
  return { open, close }
}

function nextTradingSessionOpen(date) {
  const { ist } = toIstParts(date)
  const { open } = sessionBounds(date)
  if (ist <= open && isTradingDay(date)) return open
  let candidate = new Date(ist)
  do {
    candidate = new Date(candidate.getTime() + 24 * 60 * 60 * 1000)
  } while (!isTradingDay(candidate))
  return sessionBounds(candidate).open
}

/** When the next `interval` candle should close, mirroring
 * market_data/session.py's next_candle_close() -- aligned to the session
 * open, stepped by the interval, clamped to session close. */
export function nextCandleClose(interval, date = new Date()) {
  const { ist } = toIstParts(date)

  if (interval === '1d') {
    const { close } = sessionBounds(date)
    if (ist < close && isTradingDay(date)) return close
    return sessionBounds(nextTradingSessionOpen(date)).close
  }

  const minutes = INTERVAL_MINUTES[interval]
  if (!minutes) throw new Error(`unsupported interval for candle-close math: ${interval}`)

  if (!isMarketOpen(date)) {
    const open = nextTradingSessionOpen(date)
    return new Date(open.getTime() + minutes * 60_000)
  }

  const { open, close } = sessionBounds(date)
  const elapsedMinutes = (ist - open) / 60_000
  const candlesElapsed = Math.floor(elapsedMinutes / minutes)
  const candidate = new Date(open.getTime() + minutes * (candlesElapsed + 1) * 60_000)
  return candidate < close ? candidate : close
}

/** Milliseconds until the next candle close, plus a small buffer for
 * provider publish lag -- what a poller should actually wait, rather than
 * guessing a flat interval regardless of the selected timeframe. */
export function msUntilNextClose(interval, bufferMs = 10_000, date = new Date()) {
  const close = nextCandleClose(interval, date)
  return Math.max(bufferMs, close.getTime() - date.getTime() + bufferMs)
}
