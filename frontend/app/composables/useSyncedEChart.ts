import type { ECharts, EChartsOption } from 'echarts'

export interface SyncedEChartHooks {
  onPlotClick?: (xValue: number) => void
}

/**
 * SRP / OCP: encapsula el ciclo de vida de una instancia Apache ECharts
 * (inicialización cliente, sincronización por grupo, ResizeObserver, clic en cuadrícula y limpieza).
 */
export function useSyncedEChart(
  containerRef: Ref<HTMLElement | null>,
  optionSource: () => EChartsOption,
  syncGroup = 'thermal-sync',
  hooks?: SyncedEChartHooks
) {
  let chartInstance: ECharts | null = null
  let resizeObserver: ResizeObserver | null = null
  let zrClickHandler: ((event: { offsetX: number; offsetY: number }) => void) | null = null

  async function mountChart() {
    if (!containerRef.value) return
    const echarts = await import('echarts')
    if (!chartInstance) {
      chartInstance = echarts.init(containerRef.value)
      chartInstance.group = syncGroup
      echarts.connect(syncGroup)

      if (hooks?.onPlotClick) {
        zrClickHandler = (event: { offsetX: number; offsetY: number }) => {
          if (!chartInstance) return
          const pointInPixel: [number, number] = [event.offsetX, event.offsetY]
          if (!chartInstance.containPixel('grid', pointInPixel)) return
          const converted = chartInstance.convertFromPixel({ xAxisIndex: 0 }, event.offsetX)
          const xVal = Array.isArray(converted) ? Number(converted[0]) : Number(converted)
          if (Number.isFinite(xVal)) {
            hooks.onPlotClick?.(xVal)
          }
        }
        chartInstance.getZr().on('click', zrClickHandler as any)
      }
    }
    chartInstance.setOption(optionSource(), true)
  }

  function updateChart() {
    if (chartInstance) {
      chartInstance.setOption(optionSource(), true)
    }
  }

  onMounted(async () => {
    await nextTick()
    await mountChart()
    if (containerRef.value) {
      resizeObserver = new ResizeObserver(() => {
        chartInstance?.resize()
      })
      resizeObserver.observe(containerRef.value)
    }
  })

  onBeforeUnmount(() => {
    if (chartInstance && zrClickHandler) {
      chartInstance.getZr().off('click', zrClickHandler as any)
    }
    resizeObserver?.disconnect()
    chartInstance?.dispose()
    chartInstance = null
  })

  return { updateChart }
}
