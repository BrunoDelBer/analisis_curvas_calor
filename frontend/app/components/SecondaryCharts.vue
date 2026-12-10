<template>
  <section class="card">
    <div class="card-header">
      <div>
        <h2 class="card-title">Análisis Diferencial, Derivadas y Avance de Fase</h2>
        <p class="card-subtitle">
          {{ activeStrategy.describe(result) }}
        </p>
      </div>

      <div class="tab-group" role="tablist">
        <button
          v-for="strategy in strategies"
          :key="strategy.key"
          type="button"
          class="tab-btn"
          :class="{ active: activeKey === strategy.key }"
          @click="activeKey = strategy.key"
        >
          {{ strategy.label }}
        </button>
      </div>
    </div>

    <ClientOnly>
      <div ref="chartEl" class="chart-box-secondary" :class="{ 'chart-picking': isPicking }" />
      <template #fallback>
        <div class="chart-box-secondary chart-placeholder">Cargando gráfica sincronizada...</div>
      </template>
    </ClientOnly>
  </section>
</template>

<script setup lang="ts">
import type { SelectedTimeRange } from '~/composables/useChartRangePicker'
import { DEFAULT_SECONDARY_CHART_STRATEGIES } from '~/services/charts/secondaryChartStrategies'
import type { SecondaryChartKey, SecondaryChartStrategy } from '~/types/contracts'
import type { ThermalAnalysisResponse } from '~/types/thermal'

const props = withDefaults(
  defineProps<{
    result: ThermalAnalysisResponse
    breakOnGaps?: boolean
    strategies?: readonly SecondaryChartStrategy[]
  }>(),
  {
    breakOnGaps: true,
    strategies: () => DEFAULT_SECONDARY_CHART_STRATEGIES,
  }
)

const emit = defineEmits<{
  (e: 'select-range', range: SelectedTimeRange): void
}>()

const activeKey = ref<SecondaryChartKey>(props.strategies[0]?.key ?? 'delta')
const chartEl = ref<HTMLElement | null>(null)
const { theme } = useTheme()
const { isPicking, firstPointS, recordClick } = useChartRangePicker()

const activeStrategy = computed<SecondaryChartStrategy>(() => {
  return props.strategies.find((s) => s.key === activeKey.value) ?? props.strategies[0]!
})

const { updateChart } = useSyncedEChart(
  chartEl,
  () =>
    activeStrategy.value.buildOption(
      props.result,
      props.breakOnGaps,
      theme.value,
      isPicking.value ? firstPointS.value : null,
      isPicking.value
    ),
  'thermal-sync',
  {
    isPickingActive: () => isPicking.value,
    onPlotClick: (xVal) => {
      const range = recordClick(xVal)
      if (range) {
        emit('select-range', range)
      }
    },
  }
)

watch(
  () => props.result,
  () => {
    updateChart(true)
  }
)

watch([activeKey, () => props.breakOnGaps, theme, isPicking, firstPointS], () => {
  updateChart(false)
})
</script>

<style scoped>
.chart-picking {
  cursor: crosshair;
  user-select: none;
}

.chart-picking :deep(canvas) {
  cursor: crosshair !important;
}

.chart-placeholder {
  display: grid;
  place-items: center;
  color: var(--text-soft);
  font-size: 0.88rem;
  background: var(--surface-subtle);
  border-radius: var(--radius-md);
}
</style>
