<template>
  <section class="card">
    <div class="card-header">
      <div>
        <h2 class="card-title">Curva Térmica Principal: Pt100 Sustancia vs. Pt100 Baño María</h2>
        <p class="card-subtitle">
          Verde = <strong>Plateau</strong> (calor latente) · Gris punteado = <strong>Cortes/huecos</strong>.
          Usa <strong>Seleccionar intervalo (2 clics)</strong> para centrar todo el análisis entre dos puntos de la gráfica.
        </p>
      </div>
      <div class="chart-toggles">
        <button
          type="button"
          class="btn btn-sm"
          :class="isPicking ? 'btn-accent' : 'btn-primary'"
          @click="togglePicking"
        >
          {{ isPicking ? '✕ Cancelar selección' : '🎯 Seleccionar intervalo (2 clics)' }}
        </button>

        <button
          v-if="hasCustomRange"
          type="button"
          class="btn btn-sm"
          @click="emit('reset-range')"
        >
          ↺ Ver curva completa
        </button>

        <span
          class="badge"
          :class="result.summary.mode === 'cooling' ? 'badge-cooling' : 'badge-heating'"
        >
          {{ result.summary.mode === 'cooling' ? 'Enfriamiento / Solidificación' : 'Calentamiento / Fusión' }}
        </span>
        <label class="toggle-check">
          <input v-model="breakOnGaps" type="checkbox" />
          <span>Interrumpir en huecos</span>
        </label>
        <label class="toggle-check">
          <input v-model="showRaw" type="checkbox" />
          <span>Señal cruda Pt100</span>
        </label>
      </div>
    </div>

    <div v-if="isPicking" class="picker-banner">
      <template v-if="firstPointS === null">
        <strong>Paso 1 de 2:</strong> haz clic sobre cualquier punto dentro de la gráfica para fijar el inicio
        <span class="picker-hint">(presiona <kbd>Esc</kbd> para cancelar)</span>.
      </template>
      <template v-else>
        <strong>Inicio fijado en <span class="mono">{{ firstPointS.toFixed(1) }} s</span> — Paso 2 de 2:</strong>
        haz clic en el segundo punto para centrar el análisis entre ambos clics.
      </template>
      <span v-if="hoverTimeS !== null" class="badge badge-neutral mono">
        Cursor: {{ hoverTimeS.toFixed(1) }} s
      </span>
      <span v-if="validationMsg" class="picker-warn">{{ validationMsg }}</span>
    </div>

    <ClientOnly>
      <div ref="chartEl" class="chart-box" :class="{ 'chart-picking': isPicking }" />
      <template #fallback>
        <div class="chart-box chart-placeholder">Cargando gráfica interactiva Apache ECharts...</div>
      </template>
    </ClientOnly>
  </section>
</template>

<script setup lang="ts">
import type { SelectedTimeRange } from '~/composables/useChartRangePicker'
import { defaultMainChartBuilder } from '~/services/charts/mainChartBuilder'
import type { MainChartOptionBuilder } from '~/types/contracts'
import type { ThermalAnalysisResponse } from '~/types/thermal'

const props = withDefaults(
  defineProps<{
    result: ThermalAnalysisResponse
    hasCustomRange?: boolean
    optionBuilder?: MainChartOptionBuilder
  }>(),
  {
    hasCustomRange: false,
    optionBuilder: () => defaultMainChartBuilder,
  }
)

const emit = defineEmits<{
  (e: 'select-range', range: SelectedTimeRange): void
  (e: 'reset-range'): void
}>()

const breakOnGaps = defineModel<boolean>('breakOnGaps', { default: true })
const { theme } = useTheme()
const { isPicking, firstPointS, validationMsg, togglePicking, cancelPicking, recordClick } =
  useChartRangePicker()

const chartEl = ref<HTMLElement | null>(null)
const showRaw = ref(false)
const hoverTimeS = ref<number | null>(null)

const { updateChart } = useSyncedEChart(
  chartEl,
  () =>
    props.optionBuilder.buildOption(props.result, {
      showRaw: showRaw.value,
      breakOnGaps: breakOnGaps.value,
      theme: theme.value,
      isPicking: isPicking.value,
      pickStartTimeS: isPicking.value ? firstPointS.value : null,
    }),
  'thermal-sync',
  {
    isPickingActive: () => isPicking.value,
    onPlotHover: (xVal) => {
      hoverTimeS.value = xVal
    },
    onPlotClick: (xVal) => {
      const range = recordClick(xVal)
      if (range) {
        hoverTimeS.value = null
        emit('select-range', range)
      }
    },
  }
)

function onKeyDown(e: KeyboardEvent) {
  if (e.key === 'Escape' && isPicking.value) {
    cancelPicking()
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeyDown)
})

watch(
  () => props.result,
  () => {
    updateChart(true)
  }
)

watch([showRaw, breakOnGaps, theme, isPicking, firstPointS], () => {
  updateChart(false)
})
</script>

<style scoped>
.chart-toggles {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  flex-wrap: wrap;
}

.toggle-check {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.82rem;
  color: var(--text-muted);
  cursor: pointer;
}

.picker-banner {
  margin-bottom: 0.75rem;
  padding: 0.6rem 0.9rem;
  border-radius: var(--radius-sm);
  background: var(--finding-info-bg);
  border: 1px solid var(--finding-info-border);
  color: var(--text);
  font-size: 0.83rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.picker-hint {
  color: var(--text-soft);
}

.picker-warn {
  color: var(--badge-warn-text);
  font-weight: 600;
}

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
