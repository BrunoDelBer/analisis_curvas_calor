<template>
  <section class="kpi-grid">
    <article class="kpi-card" style="border-left-color: var(--accent-plateau)">
      <div class="kpi-label">Plateau (Meseta Térmica)</div>
      <div class="kpi-value mono">
        <template v-if="result.plateau.detected && result.plateau.mean_temp_c !== null">
          {{ formatNumber(result.plateau.mean_temp_c) }} °C
        </template>
        <template v-else>No detectado</template>
      </div>
      <div v-if="result.plateau.detected" class="kpi-meta mono">
        t: {{ formatNumber(result.plateau.start_time_s, 1) }}s → {{ formatNumber(result.plateau.end_time_s, 1) }}s
        ({{ formatNumber(result.plateau.duration_s, 1) }}s)
      </div>
      <div v-if="result.plateau.detected" class="kpi-meta">
        Pendiente: <span class="mono">{{ formatNumber(result.plateau.slope_c_per_min, 3) }} °C/min</span> ·
        σ: <span class="mono">{{ formatNumber(result.plateau.std_temp_c, 3) }} °C</span>
      </div>
    </article>

    <article class="kpi-card" style="border-left-color: var(--accent-liquidus)">
      <div class="kpi-label">Liquidus (T_L)</div>
      <div class="kpi-value mono">
        <template v-if="result.liquidus">
          {{ formatNumber(result.liquidus.temperature_c) }} °C
        </template>
        <template v-else>—</template>
      </div>
      <div v-if="result.liquidus" class="kpi-meta mono">
        En t = {{ formatNumber(result.liquidus.time_s, 1) }}s · T_baño = {{ formatNumber(result.liquidus.bath_temp_c) }} °C
      </div>
      <div class="kpi-meta">
        {{
          result.summary.mode === 'heating'
            ? 'Último cristal desaparece (100 % líquido).'
            : 'Inicio de equilibrio de solidificación primaria.'
        }}
      </div>
    </article>

    <article class="kpi-card" style="border-left-color: var(--accent-solidus)">
      <div class="kpi-label">Solidus (T_S)</div>
      <div class="kpi-value mono">
        <template v-if="result.solidus">
          {{ formatNumber(result.solidus.temperature_c) }} °C
        </template>
        <template v-else>—</template>
      </div>
      <div v-if="result.solidus" class="kpi-meta mono">
        En t = {{ formatNumber(result.solidus.time_s, 1) }}s
        <template v-if="transitionRange !== null">
          · ΔT_fase = {{ formatNumber(transitionRange) }} °C
        </template>
      </div>
      <div class="kpi-meta">
        {{
          result.summary.mode === 'heating'
            ? 'Inicio de fusión (aparece el primer líquido).'
            : 'Fin del plateau (solidificación completa).'
        }}
      </div>
    </article>

    <article
      class="kpi-card"
      :style="{
        borderLeftColor: result.supercooling.detected
          ? 'var(--accent-supercool)'
          : 'var(--accent-substance)',
      }"
    >
      <div class="kpi-label">
        {{ result.supercooling.detected ? 'Sobreenfriamiento y Calor Latente' : 'Diferencial Baño (ΔT) y Calor Latente' }}
      </div>
      <div class="kpi-value mono">
        <template v-if="result.supercooling.detected && result.supercooling.undercooling_delta_c !== null">
          ΔT_sub = {{ formatNumber(result.supercooling.undercooling_delta_c) }} °C
        </template>
        <template v-else-if="result.latent_heat.peak_delta_t_c !== null">
          {{ formatNumber(result.latent_heat.peak_delta_t_c) }} °C
        </template>
        <template v-else>—</template>
      </div>
      <div v-if="result.supercooling.detected && result.supercooling.min_point" class="kpi-meta mono">
        T_mín = {{ formatNumber(result.supercooling.min_point.temperature_c) }} °C
        (t={{ formatNumber(result.supercooling.min_point.time_s, 1) }}s)
      </div>
      <div class="kpi-meta">
        Pico ΔT (sust − baño):
        <span class="mono">{{ formatNumber(result.latent_heat.peak_delta_t_c) }} °C</span>
        <template v-if="result.latent_heat.latent_area_c !== null">
          · Área ΔH/c_p: <span class="mono">{{ formatNumber(result.latent_heat.latent_area_c, 1) }} °C</span>
        </template>
      </div>
    </article>

    <article
      v-if="result.calibration"
      class="kpi-card"
      style="border-left-color: var(--accent-bath)"
    >
      <div class="kpi-label">Calibración Pt100 vs. T_ref</div>
      <div class="kpi-value mono">
        {{ formatSignedNumber(result.calibration.liquidus_error_c) }} °C
      </div>
      <div class="kpi-meta mono">
        Ref: {{ formatNumber(result.calibration.reference_temp_c) }} °C · Error plateau:
        {{ formatSignedNumber(result.calibration.plateau_error_c) }} °C
      </div>
      <div class="kpi-meta">
        Offset sugerido Pt100:
        <strong class="mono">{{ formatSignedNumber(result.calibration.suggested_offset_c) }} °C</strong>
      </div>
    </article>
  </section>
</template>

<script setup lang="ts">
import type { ThermalAnalysisResponse } from '~/types/thermal'
import { formatNumber, formatSignedNumber } from '~/utils/formatters'

const props = defineProps<{
  result: ThermalAnalysisResponse
}>()

const transitionRange = computed(() => {
  if (!props.result.liquidus || !props.result.solidus) return null
  return Math.abs(props.result.liquidus.temperature_c - props.result.solidus.temperature_c)
})
</script>
