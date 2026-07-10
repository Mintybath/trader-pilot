// App.jsx -- router + onboarding gate. Pages are lazy-loaded (code split)
// behind skeleton fallbacks, so no route ever shows a blank screen.

import { Suspense, lazy } from 'react'
import { HashRouter, Navigate, Route, Routes } from 'react-router-dom'
import Background from './effects/Background'
import Shell from './app/Shell'
import ErrorBoundary from './ui/ErrorBoundary'
import { SkeletonCard } from './ui/primitives'
import { useQuery } from './lib/query'
import { api } from './lib/api'

const MarketScanner = lazy(() => import('./pages/MarketScanner'))
const ScannerDetail = lazy(() => import('./pages/ScannerDetail'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const MarketOverview = lazy(() => import('./pages/MarketOverview'))
const Watchlist = lazy(() => import('./pages/Watchlist'))
const TradeAnalysis = lazy(() => import('./pages/TradeAnalysis'))
const Journal = lazy(() => import('./pages/Journal'))
const Analytics = lazy(() => import('./pages/Analytics'))
const Settings = lazy(() => import('./pages/Settings'))
const Help = lazy(() => import('./pages/Help'))
const Onboarding = lazy(() => import('./pages/Onboarding'))

function PageFallback() {
  return (
    <div style={{ display: 'grid', gap: 16 }}>
      <SkeletonCard lines={2} height={22} />
      <SkeletonCard lines={5} />
    </div>
  )
}

function Page({ children }) {
  return (
    <ErrorBoundary>
      <Suspense fallback={<PageFallback />}>{children}</Suspense>
    </ErrorBoundary>
  )
}

function OnboardingGate({ children }) {
  // localStorage mirror boots instantly; the settings table is the durable
  // source of truth (survives browser-data clears).
  const seenLocally = localStorage.getItem('tp_onboarded') === '1'
  const settings = useQuery('settings', api.settings, { ttl: 60_000, enabled: !seenLocally })

  if (seenLocally) return children
  if (settings.loading) return <PageFallback />
  if (settings.data && !settings.data.onboarding_complete) return <Navigate to="/onboarding" replace />
  if (settings.data?.onboarding_complete) localStorage.setItem('tp_onboarded', '1')
  return children
}

export default function App() {
  return (
    <HashRouter>
      <Background />
      <Routes>
        <Route
          path="/onboarding"
          element={
            <Page>
              <Onboarding />
            </Page>
          }
        />
        <Route
          element={
            <OnboardingGate>
              <Shell />
            </OnboardingGate>
          }
        >
          <Route path="/" element={<Page><MarketScanner /></Page>} />
          <Route path="/scanner/:ticker" element={<Page><ScannerDetail /></Page>} />
          <Route path="/dashboard" element={<Page><Dashboard /></Page>} />
          <Route path="/market" element={<Page><MarketOverview /></Page>} />
          <Route path="/watchlist" element={<Page><Watchlist /></Page>} />
          <Route path="/analysis" element={<Page><TradeAnalysis /></Page>} />
          <Route path="/analysis/:ticker" element={<Page><TradeAnalysis /></Page>} />
          <Route path="/journal" element={<Page><Journal /></Page>} />
          <Route path="/analytics" element={<Page><Analytics /></Page>} />
          <Route path="/settings" element={<Page><Settings /></Page>} />
          <Route path="/help" element={<Page><Help /></Page>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </HashRouter>
  )
}
