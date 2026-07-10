// state/store.js -- zustand stores for UI state only. Server data lives in
// lib/query.js's cache; durable preferences live in the settings API.

import { create } from 'zustand'

export const useMarketStore = create((set) => ({
  selectedTicker: null,
  interval: '15m',
  sessions: 1,
  selectTicker: (selectedTicker) => set({ selectedTicker }),
  setInterval: (interval) => set({ interval }),
  setSessions: (sessions) => set({ sessions }),
}))

export const useUiStore = create((set) => ({
  sidebarCollapsed: false,
  onboardingStep: 0,
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setOnboardingStep: (onboardingStep) => set({ onboardingStep }),
}))
