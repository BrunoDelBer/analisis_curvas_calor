<template>
  <section class="card">
    <div class="card-header">
      <div>
        <h2 class="card-title">1. Fuente de Datos (Excel .xlsx / .xlsm / .xls o CSV)</h2>
        <p class="card-subtitle">
          Sube el archivo generado por tu Arduino/ESP32 (2× RTD Pt100: sustancia y baño María) o carga uno de los ensayos incluidos.
        </p>
      </div>
      <div class="sample-actions">
        <button
          v-for="sample in samples"
          :key="sample.id"
          type="button"
          class="btn btn-sm"
          :class="activeSampleId === sample.id && !selectedFile ? 'btn-accent' : ''"
          :disabled="loading"
          :title="sample.description"
          @click="emit('select-sample', sample.id)"
        >
          {{ sample.id === 'laurico_puro_esp32' ? '🧪' : sample.mode === 'cooling' ? '❄' : '🔥' }}
          {{ sample.name }}
        </button>
      </div>
    </div>

    <div
      class="dropzone"
      :class="{ 'dropzone-active': isDragging }"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
      @drop.prevent="onDrop"
    >
      <input
        ref="fileInput"
        type="file"
        accept=".xlsx,.xlsm,.xls,.csv,.tsv"
        class="sr-only"
        @change="onFileChange"
      />
      <div class="dropzone-content">
        <div class="dropzone-title">
          <template v-if="selectedFile">
            Archivo seleccionado: <span class="mono">{{ selectedFile.name }}</span>
          </template>
          <template v-else-if="inspection">
            Dataset activo: <span class="mono">{{ inspection.filename }}</span>
            <span class="badge badge-neutral mono" style="margin-left: 0.4rem">
              .{{ inspection.file_format }} · {{ inspection.row_count.toLocaleString('es-MX') }} filas
            </span>
          </template>
          <template v-else>
            Arrastra aquí tu archivo <span class="mono">.xlsx</span>, <span class="mono">.xlsm</span> o <span class="mono">.csv</span>
          </template>
        </div>
        <div class="dropzone-hint">
          Limpieza automática con <strong>Polars</strong>: deduplicación por <code>(Numero_Lectura, timestamp)</code>, filtrado de fallos Pt100 y detección de huecos.
        </div>
      </div>
      <button type="button" class="btn btn-primary" :disabled="loading" @click="fileInput?.click()">
        Seleccionar archivo
      </button>
    </div>

    <div v-if="inspection" class="mapping-section">
      <div class="mapping-title">Mapeo de hoja y columnas detectadas</div>
      <div class="field-grid">
        <div v-if="inspection.file_format !== 'csv'" class="field">
          <label for="sheet-select">Hoja de Excel</label>
          <select
            id="sheet-select"
            :value="config.sheet_name ?? inspection.selected_sheet"
            @change="onSheetChange"
          >
            <option v-for="sheet in inspection.sheet_names" :key="sheet" :value="sheet">
              {{ sheet }}
            </option>
          </select>
        </div>

        <div class="field">
          <label for="time-col">Columna de Tiempo (timestamp)</label>
          <select id="time-col" v-model="config.time_col">
            <option v-for="col in inspection.columns" :key="col" :value="col">{{ col }}</option>
          </select>
        </div>

        <div class="field">
          <label for="reading-col">Numero_Lectura (deduplicación)</label>
          <select id="reading-col" :value="config.reading_col ?? ''" @change="onReadingColChange">
            <option value="">Ninguna (solo timestamp)</option>
            <option v-for="col in inspection.columns" :key="col" :value="col">{{ col }}</option>
          </select>
        </div>

        <div class="field">
          <label for="time-unit">Unidad de Tiempo</label>
          <select id="time-unit" v-model="config.time_unit">
            <option value="auto">Automática ({{ inspection.detected_time_unit }})</option>
            <option value="s">Segundos (s)</option>
            <option value="ms">Milisegundos ESP32 (ms)</option>
            <option value="min">Minutos (min)</option>
            <option value="datetime">Fecha / Hora (timestamp)</option>
          </select>
        </div>

        <div class="field">
          <label for="sub-col">Pt100 Sustancia (°C)</label>
          <select id="sub-col" v-model="config.substance_col">
            <option v-for="col in inspection.columns" :key="col" :value="col">{{ col }}</option>
          </select>
        </div>

        <div class="field">
          <label for="bath-col">Pt100 Baño María (°C)</label>
          <select id="bath-col" v-model="config.bath_col">
            <option v-for="col in inspection.columns" :key="col" :value="col">{{ col }}</option>
          </select>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import type { AnalysisRequestConfig, ExcelInspectResponse, SampleFileInfo } from '~/types/thermal'

defineProps<{
  samples: SampleFileInfo[]
  activeSampleId: string | null
  selectedFile: File | null
  inspection: ExcelInspectResponse | null
  loading: boolean
}>()

const config = defineModel<AnalysisRequestConfig>('config', { required: true })

const emit = defineEmits<{
  (e: 'select-file', file: File): void
  (e: 'select-sample', sampleId: string): void
  (e: 'change-sheet', sheetName: string): void
}>()

const fileInput = ref<HTMLInputElement | null>(null)
const isDragging = ref(false)

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) {
    emit('select-file', file)
  }
  input.value = ''
}

function onDrop(event: DragEvent) {
  isDragging.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) {
    emit('select-file', file)
  }
}

function onSheetChange(event: Event) {
  const select = event.target as HTMLSelectElement
  config.value.sheet_name = select.value
  emit('change-sheet', select.value)
}

function onReadingColChange(event: Event) {
  const val = (event.target as HTMLSelectElement).value
  config.value.reading_col = val === '' ? null : val
}
</script>

<style scoped>
.sample-actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.dropzone {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  padding: 1rem 1.2rem;
  border: 2px dashed var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.dropzone-active {
  border-color: var(--accent-bath);
  background: var(--dropzone-active-bg);
}

.dropzone-title {
  font-weight: 600;
  font-size: 0.92rem;
  color: var(--text);
}

.dropzone-hint {
  font-size: 0.79rem;
  color: var(--text-soft);
  margin-top: 0.2rem;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
}

.mapping-section {
  margin-top: 1.1rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border);
}

.mapping-title {
  font-size: 0.8rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-soft);
  margin-bottom: 0.7rem;
}
</style>
