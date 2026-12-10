<template>
  <!-- Modo 1: Archivo no procesable (diagnóstico estructurado HTTP 422 / error) -->
  <section v-if="errorPayload" class="card quality-card quality-error">
    <div class="card-header" style="margin-bottom: 0.75rem">
      <div>
        <h2 class="card-title error-title">
          No se pudo procesar el archivo correctamente
        </h2>
        <p class="card-subtitle error-subtitle">
          {{ errorPayload.detail }}
        </p>
      </div>
      <span class="badge badge-error">Diagnóstico de error</span>
    </div>

    <div class="diag-columns">
      <div>
        <div class="diag-heading">¿Por qué ocurrió?</div>
        <ul class="diag-list">
          <li v-for="(reason, idx) in errorPayload.reasons" :key="idx">{{ reason }}</li>
        </ul>
      </div>
      <div v-if="errorPayload.recommendations.length">
        <div class="diag-heading">Qué puedes hacer para solucionarlo</div>
        <ul class="diag-list">
          <li v-for="(rec, idx) in errorPayload.recommendations" :key="idx">{{ rec }}</li>
        </ul>
      </div>
    </div>
  </section>

  <!-- Modo 2: Archivo procesado con reporte de calidad y recomendaciones -->
  <section v-else-if="report" class="card quality-card" :class="`quality-${report.grade}`">
    <div class="card-header" style="margin-bottom: 0.8rem">
      <div>
        <div class="quality-title-row">
          <h2 class="card-title">Diagnóstico de Limpieza y Calidad del Archivo</h2>
          <span class="badge mono" :class="gradeBadgeClass">
            {{ gradeLabel }} · {{ report.score }}/100
          </span>
        </div>
        <p class="card-subtitle">{{ report.summary_text }}</p>
      </div>

      <div class="quick-actions">
        <button
          v-if="showShockTrimAction"
          type="button"
          class="btn btn-sm btn-accent"
          @click="emit('trim-shock', report.thermal_shock.suggested_end_time_s!)"
        >
          ✂ Recortar antes del choque térmico (t ≤ {{ report.thermal_shock.suggested_end_time_s?.toFixed(0) }} s)
        </button>
        <button
          v-if="showIceBathAction"
          type="button"
          class="btn btn-sm btn-primary"
          @click="
            emit('apply-ice-offsets', {
              substanceOffset: report.ice_bath_hint.suggested_substance_offset_c!,
              bathOffset: report.ice_bath_hint.suggested_bath_offset_c!,
            })
          "
        >
          ❄ Aplicar calibración 0 °C ({{ formatSignedNumber(report.ice_bath_hint.suggested_substance_offset_c, 3) }} / {{ formatSignedNumber(report.ice_bath_hint.suggested_bath_offset_c, 3) }} °C)
        </button>
      </div>
    </div>

    <div class="cleaning-chips mono">
      <span class="chip">Crudas: <strong>{{ formatInt(report.raw_rows) }}</strong></span>
      <span class="chip" :class="{ 'chip-warn': report.exact_duplicate_rows_removed > 0 }">
        Duplicados (Numero_Lectura, timestamp): <strong>{{ formatInt(report.exact_duplicate_rows_removed) }}</strong>
      </span>
      <span class="chip" :class="{ 'chip-warn': report.same_timestamp_rows_collapsed > 0 }">
        Timestamps consolidados: <strong>{{ formatInt(report.same_timestamp_rows_collapsed) }}</strong>
      </span>
      <span class="chip" :class="{ 'chip-warn': report.invalid_rows_removed > 0 }">
        Inválidas Pt100: <strong>{{ formatInt(report.invalid_rows_removed) }}</strong>
      </span>
      <span class="chip" :class="{ 'chip-warn': report.time_gaps.length > 0 }">
        Huecos temporales: <strong>{{ report.time_gaps.length }}</strong>
        <template v-if="report.time_gaps.length > 0">
          ({{ formatNumber(report.total_missing_seconds, 0) }} s)
        </template>
      </span>
    </div>

    <div v-if="report.findings.length > 0" class="findings-grid">
      <div
        v-for="finding in report.findings"
        :key="finding.code"
        class="finding-item"
        :class="`finding-${finding.severity}`"
      >
        <div class="finding-title">{{ finding.title }}</div>
        <div class="finding-detail">{{ finding.detail }}</div>
        <div class="finding-rec"><strong>Recomendación:</strong> {{ finding.recommendation }}</div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { DataQualityReport, UnprocessableFileErrorPayload } from '~/types/thermal'
import { formatInt, formatNumber, formatSignedNumber } from '~/utils/formatters'

const props = defineProps<{
  report: DataQualityReport | null
  errorPayload: UnprocessableFileErrorPayload | null
  currentWindowEndS: number | null
  currentSubOffset: number
  currentBathOffset: number
}>()

const emit = defineEmits<{
  (e: 'trim-shock', suggestedEndS: number): void
  (e: 'apply-ice-offsets', payload: { substanceOffset: number; bathOffset: number }): void
}>()

const gradeLabel = computed(() => {
  const g = props.report?.grade
  if (g === 'excellent') return 'Excelente'
  if (g === 'good') return 'Buena'
  if (g === 'warning') return 'Con advertencias'
  return 'Calidad baja'
})

const gradeBadgeClass = computed(() => {
  const g = props.report?.grade
  if (g === 'excellent' || g === 'good') return 'badge-ok'
  if (g === 'warning') return 'badge-warn'
  return 'badge-error'
})

const showShockTrimAction = computed(() => {
  const shock = props.report?.thermal_shock
  if (!shock?.detected || shock.suggested_end_time_s === null || shock.time_s === null) return false
  if (props.currentWindowEndS !== null && props.currentWindowEndS <= shock.suggested_end_time_s + 5) {
    return false
  }
  return true
})

const showIceBathAction = computed(() => {
  const ice = props.report?.ice_bath_hint
  if (
    !ice?.detected ||
    ice.suggested_substance_offset_c === null ||
    ice.suggested_bath_offset_c === null
  ) {
    return false
  }
  const alreadyApplied =
    Math.abs(props.currentSubOffset - ice.suggested_substance_offset_c) < 0.01 &&
    Math.abs(props.currentBathOffset - ice.suggested_bath_offset_c) < 0.01
  return !alreadyApplied
})
</script>

<style scoped>
.quality-card {
  border-left: 5px solid var(--border-strong);
}

.quality-excellent {
  border-left-color: #16a34a;
}

.quality-good {
  border-left-color: #0284c7;
}

.quality-warning {
  border-left-color: #d97706;
}

.quality-poor,
.quality-error {
  border-left-color: #dc2626;
  background: var(--quality-error-bg);
}

.error-title {
  color: var(--quality-error-title);
}

.error-subtitle {
  color: var(--quality-error-sub);
}

.quality-title-row {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.badge-error {
  background: var(--badge-error-bg);
  color: var(--badge-error-text);
  border-color: var(--badge-error-border);
}

.quick-actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.cleaning-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.85rem;
}

.chip {
  font-size: 0.77rem;
  padding: 0.28rem 0.65rem;
  border-radius: 999px;
  background: var(--badge-neutral-bg);
  color: var(--badge-neutral-text);
  border: 1px solid var(--badge-neutral-border);
}

.chip-warn {
  background: var(--badge-warn-bg);
  color: var(--badge-warn-text);
  border-color: var(--badge-warn-border);
}

.findings-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
  gap: 0.75rem;
}

.finding-item {
  padding: 0.75rem 0.9rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: var(--surface-subtle);
  font-size: 0.82rem;
}

.finding-warning {
  background: var(--finding-warn-bg);
  border-color: var(--finding-warn-border);
}

.finding-info {
  background: var(--finding-info-bg);
  border-color: var(--finding-info-border);
}

.finding-title {
  font-weight: 700;
  color: var(--text);
  margin-bottom: 0.25rem;
}

.finding-detail {
  color: var(--text-muted);
  margin-bottom: 0.35rem;
}

.finding-rec {
  color: var(--text);
  font-size: 0.79rem;
}

.diag-columns {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 1rem;
}

.diag-heading {
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  color: var(--quality-error-title);
  margin-bottom: 0.4rem;
}

.diag-list {
  margin: 0;
  padding-left: 1.15rem;
  font-size: 0.84rem;
  color: var(--text-muted);
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}
</style>
