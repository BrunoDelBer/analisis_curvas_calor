import type { ECharts, EChartsOption } from 'echarts'

/**
 * SRP: encapsula únicamente el ciclo de vida de una instancia Apache ECharts
 * (inicialización cliente, sincronización por grupo, ResizeObserver y limpieza).
 */
export function useSyncedEChart(
  containerRef: Ref<HTMLElement | null>,
  optionSource: () => EChartsOption,
  syncGroup = 'thermal-sync'
) {
  let chartInstance: ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  async function mountChart() {
    if (!containerRef.value) return
    const echarts = await import('echarts')
    if (!chartInstance) {
      chartInstance = echarts.init(containerRef.value)
      chartInstance.group = syncGroup
      echarts.connect(syncGroup)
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
    resizeObserver?.disconnect()
    chartInstance?.dispose()
    chartInstance = null
  })

  return { updateChart }
}
