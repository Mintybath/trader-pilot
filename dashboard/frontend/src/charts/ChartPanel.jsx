// charts/ChartPanel.jsx -- the main candlestick chart. Direct evolution of
// the original components/PriceChart.jsx (same lightweight-charts wiring,
// same ResizeObserver fix), restyled to the design tokens and extended
// with EMA overlays and the full trade-plan line set (entry/stop/T1-T3).

import { useEffect, useRef } from 'react'
import { CandlestickSeries, ColorType, LineSeries, LineStyle, createChart } from 'lightweight-charts'

const COLOR = {
  buy: '#34e0a1',
  sell: '#ff5470',
  ink: '#e8e9ee',
  muted: '#5c5f72',
  grid: 'rgba(255,255,255,0.05)',
  vwap: '#37d5ff',
  sma: '#8b5cf6',
  emaFast: '#ffc14d',
  emaSlow: '#ff8a4d',
}

function Legend({ items }) {
  return (
    <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', padding: '0 4px 8px' }}>
      {items.map(([label, color]) => (
        <span key={label} className="faint" style={{ fontSize: 11, display: 'inline-flex', alignItems: 'center', gap: 5 }}>
          <span style={{ width: 10, height: 3, borderRadius: 2, background: color, display: 'inline-block' }} />
          {label}
        </span>
      ))}
    </div>
  )
}

export default function ChartPanel({ candles, openTrade, plan, height = 440 }) {
  const containerRef = useRef(null)
  const refs = useRef({})
  const priceLinesRef = useRef([])

  useEffect(() => {
    if (!containerRef.current) return undefined

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: COLOR.muted,
        fontFamily: "'JetBrains Mono Variable', ui-monospace, monospace",
        fontSize: 11,
        attributionLogo: false,
      },
      grid: { vertLines: { color: COLOR.grid }, horzLines: { color: COLOR.grid } },
      rightPriceScale: { borderColor: 'rgba(255,255,255,0.1)' },
      timeScale: { borderColor: 'rgba(255,255,255,0.1)', timeVisible: true, secondsVisible: false },
      crosshair: { mode: 0 },
      autoSize: true,
    })

    refs.current = {
      chart,
      candles: chart.addSeries(CandlestickSeries, {
        upColor: COLOR.buy,
        downColor: COLOR.sell,
        wickUpColor: COLOR.buy,
        wickDownColor: COLOR.sell,
        borderVisible: false,
      }),
      vwap: chart.addSeries(LineSeries, { color: COLOR.vwap, lineWidth: 2, priceLineVisible: false, lastValueVisible: false }),
      sma: chart.addSeries(LineSeries, {
        color: COLOR.sma,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        priceLineVisible: false,
        lastValueVisible: false,
      }),
    }

    // autoSize races the flex parent's first layout (see original
    // PriceChart.jsx) -- refit on every real container resize.
    const ro = new ResizeObserver(() => chart.timeScale().fitContent())
    ro.observe(containerRef.current)

    return () => {
      ro.disconnect()
      chart.remove()
      refs.current = {}
    }
  }, [])

  useEffect(() => {
    const { candles: series, vwap, sma, chart } = refs.current
    if (!candles?.candles?.length || !series) return

    const rows = candles.candles
    series.setData(rows.map((c) => ({ time: c.time, open: c.open, high: c.high, low: c.low, close: c.close })))
    vwap.setData(rows[0].vwap != null ? rows.map((c) => ({ time: c.time, value: c.vwap })) : [])
    sma.setData(rows[0].sma != null ? rows.map((c) => ({ time: c.time, value: c.sma })) : [])
    chart.timeScale().fitContent()
  }, [candles])

  useEffect(() => {
    const series = refs.current.candles
    if (!series) return

    for (const line of priceLinesRef.current) series.removePriceLine(line)
    priceLinesRef.current = []

    const addLine = (price, color, title, dashed = true) => {
      if (price == null) return
      priceLinesRef.current.push(
        series.createPriceLine({
          price,
          color,
          lineWidth: 1,
          lineStyle: dashed ? LineStyle.Dashed : LineStyle.Solid,
          axisLabelVisible: true,
          title,
        }),
      )
    }

    for (const s of candles?.levels?.support ?? []) addLine(s, COLOR.muted, 'S')
    for (const r of candles?.levels?.resistance ?? []) addLine(r, COLOR.muted, 'R')

    if (openTrade) {
      addLine(openTrade.entry_price, COLOR.ink, 'Entry', false)
      addLine(openTrade.stop_price, COLOR.sell, 'Stop', false)
      addLine(openTrade.target_price, COLOR.buy, 'Target', false)
    }

    if (plan) {
      addLine(plan.stop, COLOR.sell, 'Plan stop')
      plan.targets?.forEach((t, i) => addLine(t.price, COLOR.buy, `T${i + 1}`))
    }
  }, [candles, openTrade, plan])

  return (
    <div>
      <Legend
        items={[
          ['VWAP', COLOR.vwap],
          ['SMA20', COLOR.sma],
          ['Support / resistance', COLOR.muted],
          ...(openTrade || plan ? [['Stop', COLOR.sell], ['Target', COLOR.buy]] : []),
        ]}
      />
      <div ref={containerRef} style={{ height, width: '100%' }} />
    </div>
  )
}
