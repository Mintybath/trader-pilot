import { useEffect, useRef } from 'react'
import { CandlestickSeries, ColorType, LineSeries, LineStyle, createChart } from 'lightweight-charts'

// Same meaning, same hue, everywhere in this app: green = bullish/good,
// red = bearish/critical, amber = wait/neutral. See styles/terminal.css.
const COLOR = {
  good: '#0ca30c',
  critical: '#d03b3b',
  ink: '#ffffff',
  muted: '#898781',
  border: '#2c2c2a',
  surface: '#1a1a19',
  refBlue: '#3987e5',
  refViolet: '#9085e9',
}

export default function PriceChart({ candles, openTrade }) {
  const containerRef = useRef(null)
  const chartRef = useRef(null)
  const candleSeriesRef = useRef(null)
  const vwapSeriesRef = useRef(null)
  const smaSeriesRef = useRef(null)
  const priceLinesRef = useRef([])

  // Create the chart once.
  useEffect(() => {
    if (!containerRef.current) return

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: COLOR.surface },
        textColor: COLOR.muted,
        fontFamily: "'SF Mono', 'JetBrains Mono', ui-monospace, Consolas, monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: COLOR.border },
        horzLines: { color: COLOR.border },
      },
      rightPriceScale: { borderColor: COLOR.border },
      timeScale: { borderColor: COLOR.border, timeVisible: true, secondsVisible: false },
      crosshair: { mode: 0 }, // 0 = Normal: free-moving crosshair + tooltip-style axis labels
      autoSize: true,
    })

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: COLOR.good,
      downColor: COLOR.critical,
      wickUpColor: COLOR.good,
      wickDownColor: COLOR.critical,
      borderVisible: false,
    })

    const vwapSeries = chart.addSeries(LineSeries, {
      color: COLOR.refBlue,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: false,
    })

    const smaSeries = chart.addSeries(LineSeries, {
      color: COLOR.refViolet,
      lineWidth: 1,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: false,
    })

    chartRef.current = chart
    candleSeriesRef.current = candleSeries
    vwapSeriesRef.current = vwapSeries
    smaSeriesRef.current = smaSeries

    // autoSize alone races with the container's own layout on first mount:
    // if this component paints before its flex parent has settled a final
    // width (a cold page load, not a hot-reload update), the chart can
    // initialize at a too-small size and fitContent() (in the data effect
    // below) fits to THAT size, leaving candles squeezed into a corner
    // until something else happens to trigger a resize. A ResizeObserver
    // re-fits every time the container's actual size changes, including
    // the first time it reaches its final layout size.
    const resizeObserver = new ResizeObserver(() => {
      chart.timeScale().fitContent()
    })
    resizeObserver.observe(containerRef.current)

    return () => {
      resizeObserver.disconnect()
      chart.remove()
      chartRef.current = null
    }
  }, [])

  // Push fresh candle/indicator data whenever it changes.
  useEffect(() => {
    if (!candles?.candles?.length || !candleSeriesRef.current) return

    const rows = candles.candles
    candleSeriesRef.current.setData(
      rows.map((c) => ({ time: c.time, open: c.open, high: c.high, low: c.low, close: c.close })),
    )
    if (rows[0].vwap != null) {
      vwapSeriesRef.current.setData(rows.map((c) => ({ time: c.time, value: c.vwap })))
    }
    if (rows[0].sma != null) {
      smaSeriesRef.current.setData(rows.map((c) => ({ time: c.time, value: c.sma })))
    }

    chartRef.current?.timeScale().fitContent()
  }, [candles])

  // Support/resistance + entry/stop/target as horizontal price lines --
  // redrawn whenever the levels or open trade change.
  useEffect(() => {
    const series = candleSeriesRef.current
    if (!series) return

    for (const line of priceLinesRef.current) {
      series.removePriceLine(line)
    }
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

    for (const support of candles?.levels?.support ?? []) {
      addLine(support, COLOR.muted, 'S')
    }
    for (const resistance of candles?.levels?.resistance ?? []) {
      addLine(resistance, COLOR.muted, 'R')
    }

    if (openTrade) {
      addLine(openTrade.entry_price, COLOR.ink, 'Entry')
      addLine(openTrade.stop_price, COLOR.critical, 'Stop')
      addLine(openTrade.target_price, COLOR.good, 'Target')
    }
  }, [candles, openTrade])

  return (
    <div className="price-chart-wrap">
      <div className="price-chart-legend">
        <span className="price-chart-legend-item">
          <span className="price-chart-legend-swatch" style={{ background: COLOR.refBlue }} /> VWAP
        </span>
        <span className="price-chart-legend-item">
          <span className="price-chart-legend-swatch" style={{ background: COLOR.refViolet }} /> SMA
        </span>
        <span className="price-chart-legend-item">
          <span className="price-chart-legend-swatch" style={{ background: COLOR.muted }} /> Support / resistance
        </span>
        {openTrade && (
          <>
            <span className="price-chart-legend-item">
              <span className="price-chart-legend-swatch" style={{ background: COLOR.good }} /> Target
            </span>
            <span className="price-chart-legend-item">
              <span className="price-chart-legend-swatch" style={{ background: COLOR.critical }} /> Stop
            </span>
          </>
        )}
      </div>
      <div ref={containerRef} className="price-chart-canvas" />
    </div>
  )
}
