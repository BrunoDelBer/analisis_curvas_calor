import type { ECharts, EChartsOption } from 'echarts'

export interface SyncedEChartHooks {
  isPickingActive?: () => boolean
  onPlotClick?: (xValue: number) => void
  onPlotHover?: (xValue: number | null) => void
}

/**
 * SRP / OCP: encapsula el ciclo de vida de una instancia Apache ECharts
 * (inicialización cliente, sincronización por grupo, ResizeObserver, captura robusta
 * de clics sobre la cuadrícula en fase de captura DOM y limpieza).
 */
export function useSyncedEChart(
  containerRef: Ref<HTMLElement | null>,
  optionSource: () => EChartsOption,
  syncGroup = 'thermal-sync',
  hooks?: SyncedEChartHooks
) {
  let chartInstance: ECharts | null = null
  let resizeObserver: ResizeObserver | null = null
  let attachedEl: HTMLElement | null = null
  let pointerDownPos: { x: number; y: number } | null = null

  function pixelToTimeX(px: number, py: number): number | null {
    if (!chartInstance) return null
    const point: [number, number] = [px, py]
    if (!chartInstance.containPixel('grid', point)) return null

    // Intentar conversión por seriesIndex: 0 (coordenada 2D más confiable en ECharts 5)
    try {
      const fromSeries = chartInstance.convertFromPixel({ seriesIndex: 0 }, point)
      const val = Array.isArray(fromSeries) ? Number(fromSeries[0]) : Number(fromSeries)
      if (Number.isFinite(val)) return val
    } catch {
      // Fallback a xAxisIndex
    }

    try {
      const fromAxis = chartInstance.convertFromPixel({ xAxisIndex: 0 }, px)
      const val = Array.isArray(fromAxis) ? Number(fromAxis[0]) : Number(fromAxis)
      if (Number.isFinite(val)) return val
    } catch {
      return null
    }
    return null
  }

  function getRelativeCoords(e: PointerEvent): [number, number] | null {
    if (!attachedEl) return null
    const rect = attachedEl.getBoundingClientRect()
    return [e.clientX - rect.left, e.clientY - rect.top]
  }

  function handlePointerDown(e: PointerEvent) {
    if (!hooks?.isPickingActive?.() || e.button !== 0) return
    const coords = getRelativeCoords(e)
    if (!coords) return
    const xVal = pixelToTimeX(coords[0], coords[1])
    if (xVal === null) return

    pointerDownPos = { x: coords[0], y: coords[1] }
    // Evitar que ECharts dataZoom inicie un arrastre durante el clic de selección
    e.stopPropagation()
    e.preventDefault()
  }

  function handlePointerUp(e: PointerEvent) {
    if (!hooks?.isPickingActive?.() || !pointerDownPos) return
    const start = pointerDownPos
    pointerDownPos = null

    const coords = getRelativeCoords(e)
    if (!coords) return
    const moved = Math.hypot(coords[0] - start.x, coords[1] - start.y)
    if (moved > 14) return

    const xVal = pixelToTimeX(coords[0], coords[1])
    if (xVal !== null) {
      e.stopPropagation()
      e.preventDefault()
      hooks.onPlotClick?.(xVal)
    }
  }

  function handlePointerMove(e: PointerEvent) {
    if (!hooks?.onPlotHover) return
    if (!hooks.isPickingActive?.()) {
      hooks.onPlotHover(null)
      return
    }
    const coords = getRelativeCoords(e)
    if (!coords) return
    hooks.onPlotHover(pixelToTimeX(coords[0], coords[1]))
  }

  function handlePointerLeave() {
    pointerDownPos = null
    hooks?.onPlotHover?.(null)
  }

  function attachDomListeners(el: HTMLElement) {
    if (attachedEl === el) return
    detachDomListeners()
    attachedEl = el
    if (hooks?.onPlotClick) {
      el.addEventListener('pointerdown', handlePointerDown, { capture: true })
      el.addEventListener('pointerup', handlePointerUp, { capture: true })
    }
    if (hooks?.onPlotHover) {
      el.addEventListener('pointermove', handlePointerMove, { passive: true })
      el.addEventListener('pointerleave', handlePointerLeave)
    }
  }

  function detachDomListeners() {
    if (!attachedEl) return
    attachedEl.removeEventListener('pointerdown', handlePointerDown, { capture: true })
    attachedEl.removeEventListener('pointerup', handlePointerUp, { capture: true })
    attachedEl.removeEventListener('pointermove', handlePointerMove)
    attachedEl.removeEventListener('pointerleave', handlePointerLeave)
    attachedEl = null
  }

  async function mountChart() {
    const el = containerRef.value
    if (!el) return
    const echarts = await import('echarts')
    if (!chartInstance) {
      chartInstance = echarts.init(el)
      chartInstance.group = syncGroup
      echarts.connect(syncGroup)
    }
    attachDomListeners(el)
    chartInstance.setOption(optionSource(), true)

    if (!resizeObserver) {
      resizeObserver = new ResizeObserver(() => {
        chartInstance?.resize()
      })
      resizeObserver.observe(el)
    }
  }

  function updateChart(resetZoom = false) {
    if (!chartInstance && containerRef.value) {
      void mountChart()
      return
    }
    if (chartInstance) {
      let savedZoom: { start: number; end: number } | null = null
      if (!resetZoom) {
        const currentOpt = chartInstance.getOption() as {
          dataZoom?: Array<{ start?: number; end?: number }>
        }
        const firstZoom = currentOpt.dataZoom?.[0]
        if (
          firstZoom &&
          typeof firstZoom.start === 'number' &&
          typeof firstZoom.end === 'number'
        ) {
          savedZoom = { start: firstZoom.start, end: firstZoom.end }
        }
      }

      chartInstance.setOption(optionSource(), true)

      if (savedZoom) {
        chartInstance.dispatchAction({
          type: 'dataZoom',
          start: savedZoom.start,
          end: savedZoom.end,
        })
      } else {
        chartInstance.dispatchAction({ type: 'dataZoom', start: 0, end: 100 })
      }
    }
  }

  watch(containerRef, (el) => {
    if (el && !chartInstance) {
      void mountChart()
    }
  })

  onMounted(async () => {
    await nextTick()
    await mountChart()
  })

  onBeforeUnmount(() => {
    detachDomListeners()
    resizeObserver?.disconnect()
    resizeObserver = null
    chartInstance?.dispose()
    chartInstance = null
  })

  return { updateChart }
}
