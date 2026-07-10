// effects/Background.jsx -- the single animated backdrop layer: a slow
// gradient mesh of floating glow orbs on one canvas, a faint grid, a noise
// texture, and a pointer-following light. One rAF loop, capped ~30fps,
// paused when the tab is hidden, static under prefers-reduced-motion.

import { useEffect, useRef } from 'react'

const ORBS = [
  { hue: 195, radius: 420, speed: 0.11, phase: 0.0, alpha: 0.055 },
  { hue: 262, radius: 520, speed: 0.07, phase: 2.1, alpha: 0.05 },
  { hue: 158, radius: 300, speed: 0.09, phase: 4.2, alpha: 0.035 },
]

// Tiny pre-rendered noise tile (data URI would need base64 assets; a canvas
// tile keeps it self-contained and equally offline).
function makeNoiseTile() {
  const tile = document.createElement('canvas')
  tile.width = tile.height = 128
  const ctx = tile.getContext('2d')
  const img = ctx.createImageData(128, 128)
  for (let i = 0; i < img.data.length; i += 4) {
    const v = Math.random() * 255
    img.data[i] = img.data[i + 1] = img.data[i + 2] = v
    img.data[i + 3] = 8 // very subtle
  }
  ctx.putImageData(img, 0, 0)
  return tile
}

export default function Background() {
  const canvasRef = useRef(null)
  const mouse = useRef({ x: 0.5, y: 0.35 })

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const noise = makeNoiseTile()
    let raf = 0
    let last = 0
    let running = true

    const resize = () => {
      canvas.width = window.innerWidth
      canvas.height = window.innerHeight
    }
    resize()

    const onMouse = (e) => {
      mouse.current = { x: e.clientX / window.innerWidth, y: e.clientY / window.innerHeight }
    }

    const draw = (t) => {
      const { width: w, height: h } = canvas
      ctx.clearRect(0, 0, w, h)

      // base vertical wash
      const wash = ctx.createLinearGradient(0, 0, 0, h)
      wash.addColorStop(0, '#0a0a12')
      wash.addColorStop(1, '#050507')
      ctx.fillStyle = wash
      ctx.fillRect(0, 0, w, h)

      // floating orbs
      const time = t / 1000
      for (const orb of ORBS) {
        const x = w * (0.5 + 0.38 * Math.sin(time * orb.speed + orb.phase))
        const y = h * (0.42 + 0.3 * Math.cos(time * orb.speed * 1.3 + orb.phase))
        const g = ctx.createRadialGradient(x, y, 0, x, y, orb.radius)
        g.addColorStop(0, `hsla(${orb.hue}, 90%, 60%, ${orb.alpha})`)
        g.addColorStop(1, 'transparent')
        ctx.fillStyle = g
        ctx.fillRect(0, 0, w, h)
      }

      // pointer light
      const mx = mouse.current.x * w
      const my = mouse.current.y * h
      const light = ctx.createRadialGradient(mx, my, 0, mx, my, 500)
      light.addColorStop(0, 'rgba(120, 160, 255, 0.045)')
      light.addColorStop(1, 'transparent')
      ctx.fillStyle = light
      ctx.fillRect(0, 0, w, h)

      // grid overlay
      ctx.strokeStyle = 'rgba(255,255,255,0.022)'
      ctx.lineWidth = 1
      const step = 56
      ctx.beginPath()
      for (let x = 0.5; x < w; x += step) {
        ctx.moveTo(x, 0)
        ctx.lineTo(x, h)
      }
      for (let y = 0.5; y < h; y += step) {
        ctx.moveTo(0, y)
        ctx.lineTo(w, y)
      }
      ctx.stroke()

      // noise
      ctx.fillStyle = ctx.createPattern(noise, 'repeat')
      ctx.fillRect(0, 0, w, h)
    }

    const loop = (t) => {
      if (!running) return
      if (t - last >= 33) {
        // ~30fps is plenty for a backdrop
        last = t
        draw(t)
      }
      raf = requestAnimationFrame(loop)
    }

    if (reduced) {
      draw(0) // one static frame
    } else {
      raf = requestAnimationFrame(loop)
      window.addEventListener('mousemove', onMouse, { passive: true })
    }

    const onVisibility = () => {
      running = document.visibilityState === 'visible'
      if (running && !reduced) raf = requestAnimationFrame(loop)
    }
    document.addEventListener('visibilitychange', onVisibility)
    window.addEventListener('resize', resize)

    return () => {
      running = false
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
      window.removeEventListener('mousemove', onMouse)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [])

  return (
    <canvas
      ref={canvasRef}
      style={{ position: 'fixed', inset: 0, zIndex: 0, pointerEvents: 'none' }}
      aria-hidden="true"
    />
  )
}
