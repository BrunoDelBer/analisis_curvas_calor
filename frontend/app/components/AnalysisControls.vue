<template>
  <section class="card">
    <div class="card-header">
      <div>
        <h2 class="card-title">2. Parámetros de Limpieza, Ventana Temporal y Calibración</h2>
        <p class="card-subtitle">
          Recorta el intervalo de interés, ajusta la deduplicación, el suavizado Savitzky–Golay y los offsets de calibración Pt100.
        </p>
      </div>
      <div class="controls-actions">
        <button
          v-if="config.time_start_s !== null || config.time_end_s !== null"
          type="button"
          class="btn btn-sm"
          :disabled="loading"
          @click="resetTimeWindow"
        >
          Restaurar rango completo
        </button>
        <button type="button" class="btn" :disabled="!canAnalyze || loading" @click="emit('export-csv')">
          Descargar CSV limpio (Polars)
        </button>
        <button type="button" class="btn btn-primary" :disabled="!canAnalyze || loading" @click="emit('analyze')">
          {{ loading ? 'Procesando en Polars...' : 'Ejecutar análisis' }}
        </button>
      </div>
    </div>

    <div class="field-grid">
      <div class="field">
        <label for="mode-select">Régimen del ensayo</label>
        <select id="mode-select" v-model="config.mode">
          <option value="auto">Automático (detectar)</option>
          <option value="cooling">Enfriamiento / Solidificación</option>
          <option value="heating">Calentamiento / Fusión</option>
        </select>
      </div>

      <div class="field">
        <label for="dedup-select">Consolidación mismo timestamp</label>
        <select id="dedup-select" v-model="config.dedup_strategy">
          <option value="median">Mediana (recomendado)</option>
          <option value="first">Primera lectura</option>
          <option value="mean">Media aritmética</option>
        </select>
      </div>

      <div class="field">
        <label for="t-start">Tiempo inicio (s)</label>
        <input
          id="t-start"
          :value="config.time_start_s ?? ''"
          type="number"
          step="10"
          min="0"
          placeholder="Inicio (0 s)"
          @input="onNullableNumber($event, 'time_start_s')"
        />
      </div>

      <div class="field">
        <label for="t-end">Tiempo fin (s)</label>
        <input
          id="t-end"
          :value="config.time_end_s ?? ''"
          type="number"
          step="10"
          min="1"
          :placeholder="fullDurationS ? `Fin (${fullDurationS.toFixed(0)} s)` : 'Todo el archivo'"
          @input="onNullableNumber($event, 'time_end_s')"
        />
      </div>

      <div class="field">
        <label for="gap-thresh">Umbral de hueco (s)</label>
        <input
          id="gap-thresh"
          v-model.number="config.gap_threshold_s"
          type="number"
          step="1"
          min="2"
          max="600"
        />
      </div>

      <div class="field">
        <label for="smooth-win">Ventana Savitzky–Golay: <span class="mono">{{ config.smooth_window }}</span></label>
        <input
          id="smooth-win"
          v-model.number="config.smooth_window"
          type="range"
          min="5"
          max="61"
          step="2"
        />
      </div>

      <div class="field">
        <label for="slope-thresh">Umbral |dT/dt| plateau (°C/min)</label>
        <input
          id="slope-thresh"
          :value="config.plateau_slope_threshold_c_per_min ?? ''"
          type="number"
          step="0.1"
          min="0.05"
          max="30"
          placeholder="Auto (adaptativo)"
          @input="onNullableNumber($event, 'plateau_slope_threshold_c_per_min')"
        />
      </div>

      <div class="field">
        <label for="min-dur">Duración mín. plateau (s)</label>
        <input
          id="min-dur"
          v-model.number="config.min_plateau_duration_s"
          type="number"
          step="5"
          min="2"
          max="3600"
        />
      </div>

      <div class="field">
        <label for="ref-temp">T referencia teórica (°C)</label>
        <input
          id="ref-temp"
          :value="config.reference_temp_c ?? ''"
          type="number"
          step="0.01"
          placeholder="Ej. 43.20 (opcional)"
          @input="onNullableNumber($event, 'reference_temp_c')"
        />
      </div>

      <div class="field">
        <label for="sub-offset">Offset Pt100 Sustancia (°C)</label>
        <input
          id="sub-offset"
          v-model.number="config.substance_offset_c"
          type="number"
          step="0.001"
        />
      </div>

      <div class="field">
        <label for="bath-offset">Offset Pt100 Baño (°C)</label>
        <input
          id="bath-offset"
          v-model.number="config.bath_offset_c"
          type="number"
          step="0.001"
        />
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { AnalysisRequestConfig } from '~/types/thermal'

defineProps<{
  canAnalyze: boolean
  loading: boolean
  fullDurationS: number | null
}>()

const config = defineModel<AnalysisRequestConfig>('config', { required: true })

const emit = defineEmits<{
  (e: 'analyze'): void
  (e: 'export-csv'): void
}>()

function onNullableNumber(
  event: Event,
  key: 'plateau_slope_threshold_c_per_min' | 'reference_temp_c' | 'time_start_s' | 'time_end_s'
) {
  const raw = (event.target as HTMLInputElement).value.trim()
  if (raw === '') {
    config.value[key] = null
    return
  }
  const parsed = Number(raw)
  config.value[key] = Number.isFinite(parsed) ? parsed : null
}

function resetTimeWindow() {
  config.value.time_start_s = null
  config.value.time_end_s = null
  emit('analyze')
}
</script>

<style scoped>
.controls-actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}
</style>
