<template>
  <section class="card">
    <div class="card-header">
      <div>
        <h2 class="card-title">Curva Térmica Principal: Pt100 Sustancia vs. Pt100 Baño María</h2>
        <p class="card-subtitle">
          Verde = <strong>Plateau</strong> (calor latente) · Gris punteado = <strong>Cortes/huecos de adquisición</strong>.
          El zoom y el cursor están sincronizados con las gráficas inferiores.
        </p>
      </div>
      <div class="chart-toggles">
        <span
          class="badge"
          :class="result.summary.mode === 'cooling' ? 'badge-cooling' : 'badge-heating'"
        >
          {{ result.summary.mode === 'cooling' ? 'Enfriamiento / Solidificación' : 'Calentamiento / Fusión' }}
        </span>
        <label class="toggle-check">
          <input v-model="breakOnGaps" type="checkbox" />
          <span>Interrumpir trazos en huecos</span>
        </label>
        <label class="toggle-check">
          <input v-model="showRaw" type="checkbox" />
          <span>Mostrar señal cruda Pt100</span>
        </label>
      </div>
    </div>

    <ClientOnly>
      <div ref="chartEl" class="chart-box" />
      <template #fallback>
        <div class="chart-box chart-placeholder">Cargando gráfica interactiva Apache ECharts...</div>
      </template>
    </ClientOnly>
  </section>
</template>

<script setup lang="ts">
import { defaultMainChartBuilder } from '~/services/charts/mainChartBuilder'
import type { MainChartOptionBuilder } from '~/types/contracts'
import type { ThermalAnalysisResponse } from '~/types/thermal'

const props = withDefaults(
  defineProps<{
    result: ThermalAnalysisResponse
    optionBuilder?: MainChartOptionBuilder
  }>(),
  {
    optionBuilder: () => defaultMainChartBuilder,
  }
)

const breakOnGaps = defineModel<boolean>('breakOnGaps', { default: true })
const { theme } = useTheme()

const chartEl = ref<HTMLElement | null>(null)
const showRaw = ref(false)

const { updateChart } = useSyncedEChart(chartEl, () =>
  props.optionBuilder.buildOption(props.result, {
    showRaw: showRaw.value,
    breakOnGaps: breakOnGaps.value,
    theme: theme.value,
  })
)

watch([() => props.result, showRaw, breakOnGaps, theme], () => {
  updateChart()
})
</script>

<style scoped>
.chart-toggles {
  display: flex;
  align-items: center;
  gap: 0.85rem;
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

.chart-placeholder {
  display: grid;
  place-items: center;
  color: var(--text-soft);
  font-size: 0.88rem;
  background: var(--surface-subtle);
  border-radius: var(--radius-md);
}
</style>
