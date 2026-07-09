import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev-only: proxies /api/* to the Flask backend (dashboard/app.py, port
// 5057) so the browser only ever talks to one origin -- no CORS headers
// needed here or in Flask. The production build (`npm run build`) has no
// server of its own; Flask serves the built dist/ directly at the same
// origin as /api/*, so the proxy simply isn't needed there.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:5057',
    },
  },
})
