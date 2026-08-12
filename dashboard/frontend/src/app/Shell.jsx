// app/Shell.jsx -- the application chrome: collapsible glass sidebar,
// topbar with global ticker picker + data-freshness stamp, and animated
// page transitions around the routed outlet.

import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { useUiStore } from '../state/store'
import { useQuery } from '../lib/query'
import { api } from '../lib/api'
import { isMarketOpen } from '../lib/marketClock'
import SymbolSearch from '../ui/SymbolSearch'

const NAV = [
  { to: '/', label: 'Market Scanner', icon: '⚡' },
  { to: '/dashboard', label: 'Dashboard', icon: '◈' },
  { to: '/market', label: 'Market Overview', icon: '◎' },
  { to: '/watchlist', label: 'Watchlist', icon: '☰' },
  { to: '/analysis', label: 'Trade Analysis', icon: '⌖' },
  { to: '/journal', label: 'Journal', icon: '✎' },
  { to: '/analytics', label: 'Analytics', icon: '∿' },
  { to: '/settings', label: 'Settings', icon: '⚙' },
  { to: '/help', label: 'Help & Documentation', icon: '?' },
]

function MarketStatusPill() {
  // NSE hours via lib/marketClock.js -- the same session rules
  // market_data/session.py enforces server-side for candle-close timing;
  // this pill is purely informational, but now reads the one shared
  // definition instead of its own inline copy.
  const open = isMarketOpen()

  return (
    <span
      className="mono"
      style={{
        fontSize: 11,
        fontWeight: 700,
        padding: '3px 10px',
        borderRadius: 999,
        color: open ? 'var(--buy)' : 'var(--text-faint)',
        background: open ? 'var(--buy-dim)' : 'rgba(255,255,255,0.05)',
        border: '1px solid currentColor',
      }}
    >
      <span style={{ marginRight: 6 }}>●</span>
      NSE {open ? 'OPEN' : 'CLOSED'}
    </span>
  )
}

export default function Shell() {
  const location = useLocation()
  const collapsed = useUiStore((s) => s.sidebarCollapsed)
  const toggleSidebar = useUiStore((s) => s.toggleSidebar)
  const health = useQuery('health', api.health, { ttl: 60_000, refreshMs: 120_000 })

  return (
    <div style={{ position: 'relative', zIndex: 1, display: 'flex', height: '100vh' }}>
      <aside
        className="glass"
        style={{
          width: collapsed ? 68 : 224,
          margin: 12,
          marginRight: 0,
          padding: 12,
          display: 'flex',
          flexDirection: 'column',
          gap: 4,
          transition: 'width 260ms var(--ease)',
          flexShrink: 0,
        }}
      >
        <div
          style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 10px 16px', cursor: 'pointer' }}
          onClick={toggleSidebar}
          title="Toggle sidebar"
        >
          <div
            style={{
              width: 30,
              height: 30,
              borderRadius: 9,
              background: 'var(--accent-grad)',
              display: 'grid',
              placeItems: 'center',
              fontWeight: 800,
              color: '#06070c',
              flexShrink: 0,
              boxShadow: '0 0 18px rgba(89, 141, 255, 0.45)',
            }}
          >
            T
          </div>
          {!collapsed && (
            <div>
              <div style={{ fontWeight: 700, fontSize: 14, lineHeight: 1.1 }}>TraderPilot</div>
              <div className="faint" style={{ fontSize: 10, letterSpacing: '0.14em' }}>
                AI COPILOT
              </div>
            </div>
          )}
        </div>

        <nav style={{ display: 'grid', gap: 2 }}>
          {NAV.map(({ to, label, icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              title={label}
              style={({ isActive }) => ({
                display: 'flex',
                alignItems: 'center',
                gap: 12,
                padding: collapsed ? '10px 0' : '9px 12px',
                justifyContent: collapsed ? 'center' : 'flex-start',
                borderRadius: 10,
                textDecoration: 'none',
                fontSize: 13,
                fontWeight: 600,
                color: isActive ? 'var(--text)' : 'var(--text-dim)',
                background: isActive ? 'rgba(255,255,255,0.07)' : 'transparent',
                border: isActive ? '1px solid var(--border)' : '1px solid transparent',
                transition: 'background 150ms, color 150ms',
              })}
            >
              <span style={{ width: 18, textAlign: 'center', opacity: 0.9 }}>{icon}</span>
              {!collapsed && label}
            </NavLink>
          ))}

          {/* Plain static file, not a client-side route -- a real page
              load is required so the browser actually fetches guide.html
              (a NavLink here would just append it after the HashRouter's
              # and render nothing). Opens in a new tab so in-progress
              work in the app isn't lost. */}
          <a
            href="/guide.html"
            target="_blank"
            rel="noopener"
            title="Interactive Guide"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              padding: collapsed ? '10px 0' : '9px 12px',
              justifyContent: collapsed ? 'center' : 'flex-start',
              borderRadius: 10,
              textDecoration: 'none',
              fontSize: 13,
              fontWeight: 600,
              color: 'var(--text-dim)',
              border: '1px solid transparent',
              transition: 'background 150ms, color 150ms',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = 'rgba(255,255,255,0.07)'
              e.currentTarget.style.color = 'var(--text)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = 'transparent'
              e.currentTarget.style.color = 'var(--text-dim)'
            }}
          >
            <span style={{ width: 18, textAlign: 'center', opacity: 0.9 }}>✦</span>
            {!collapsed && 'Interactive Guide'}
          </a>
        </nav>

        <div style={{ marginTop: 'auto', padding: collapsed ? 0 : '0 6px', textAlign: collapsed ? 'center' : 'left' }}>
          <div className="faint" style={{ fontSize: 10, lineHeight: 1.5 }}>
            {!collapsed && 'Paper analysis only. Never executes trades.'}
          </div>
          <div className={health.error ? 'c-sell' : 'c-buy'} style={{ fontSize: 10, marginTop: 4 }}>
            ● {health.error ? 'server unreachable' : 'local server'}
          </div>
        </div>
      </aside>

      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        <header
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            padding: '16px 24px 8px',
            flexShrink: 0,
          }}
        >
          <MarketStatusPill />
          <div style={{ flex: 1 }} />
          <SymbolSearch />
          <span className="faint mono" style={{ fontSize: 11 }}>
            data: yfinance · delayed ~15-20 min
          </span>
        </header>

        <main style={{ flex: 1, overflowY: 'auto', padding: '8px 24px 24px' }}>
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  )
}
