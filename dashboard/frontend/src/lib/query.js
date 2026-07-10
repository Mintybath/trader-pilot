// lib/query.js -- a small stale-while-revalidate query layer (~100 lines,
// deliberately not a dependency). Mirrors the backend's TTL philosophy:
//   * cached data renders instantly, refresh happens in the background
//   * in-flight requests are deduped by key
//   * retryable errors back off exponentially (max 3 tries)
//   * polling respects tab visibility and pauses when hidden
// UI state lives in zustand (state/store.js); SERVER state lives here.

import { useCallback, useEffect, useRef, useState } from 'react'

const cache = new Map() // key -> {data, error, fetchedAt, promise, listeners:Set}

function entry(key) {
  if (!cache.has(key)) cache.set(key, { data: undefined, error: null, fetchedAt: 0, promise: null, listeners: new Set() })
  return cache.get(key)
}

function notify(e) {
  for (const fn of e.listeners) fn()
}

async function revalidate(key, fetcher, { retries = 3 } = {}) {
  const e = entry(key)
  if (e.promise) return e.promise // dedup concurrent callers

  e.promise = (async () => {
    let attempt = 0
    for (;;) {
      try {
        const data = await fetcher()
        Object.assign(e, { data, error: null, fetchedAt: Date.now(), promise: null })
        notify(e)
        return data
      } catch (err) {
        attempt += 1
        const canRetry = (err.retryable ?? true) && attempt < retries
        if (!canRetry) {
          Object.assign(e, { error: err, promise: null })
          notify(e)
          throw err
        }
        await new Promise((r) => setTimeout(r, 500 * 2 ** attempt))
      }
    }
  })()
  return e.promise
}

export function invalidate(keyPrefix) {
  for (const [key, e] of cache) {
    if (key.startsWith(keyPrefix)) {
      e.fetchedAt = 0
      notify(e)
    }
  }
}

/**
 * useQuery(key, fetcher, {ttl, refreshMs, enabled})
 *   ttl       : ms the cached value counts as fresh (default 20s)
 *   refreshMs : background poll interval while visible (0 = no polling)
 * Returns {data, error, loading, stale, refresh, fetchedAt}.
 */
export function useQuery(key, fetcher, { ttl = 20_000, refreshMs = 0, enabled = true } = {}) {
  const [, force] = useState(0)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  const refresh = useCallback(() => {
    if (key && enabled) revalidate(key, () => fetcherRef.current()).catch(() => {})
  }, [key, enabled])

  useEffect(() => {
    if (!key || !enabled) return undefined
    const e = entry(key)
    const listener = () => force((n) => n + 1)
    e.listeners.add(listener)

    if (Date.now() - e.fetchedAt > ttl) refresh()

    let timer = null
    const schedule = () => {
      if (refreshMs > 0 && document.visibilityState === 'visible') {
        timer = setInterval(() => {
          if (document.visibilityState === 'visible') refresh()
        }, refreshMs)
      }
    }
    schedule()
    const onVisibility = () => {
      if (timer) clearInterval(timer)
      timer = null
      if (document.visibilityState === 'visible') {
        // immediate revalidate on refocus if stale, then resume polling
        if (Date.now() - entry(key).fetchedAt > ttl) refresh()
        schedule()
      }
    }
    document.addEventListener('visibilitychange', onVisibility)

    return () => {
      e.listeners.delete(listener)
      if (timer) clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [key, enabled, ttl, refreshMs, refresh])

  const e = key ? entry(key) : { data: undefined, error: null, fetchedAt: 0 }
  return {
    data: e.data,
    error: e.error,
    loading: enabled && e.data === undefined && !e.error,
    stale: e.data !== undefined && Date.now() - e.fetchedAt > ttl,
    fetchedAt: e.fetchedAt,
    refresh,
  }
}
