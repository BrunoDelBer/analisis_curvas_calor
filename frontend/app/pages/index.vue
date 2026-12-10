<template>
  <div class="dashboard-stack">
    <ExcelUploader
      v-model:config="config"
      :samples="samples"
      :active-sample-id="activeSampleId"
      :selected-file="selectedFile"
      :inspection="inspection"
      :loading="loading"
      @select-file="handleFileSelect"
      @select-sample="handleSampleSelect"
      @change-sheet="handleSheetChange"
    />

    <AnalysisControls
      v-model:config="config"
      :can-analyze="Boolean(selectedFile || activeSampleId || activeDatasetId)"
      :loading="loading"
      :full-duration-s="result?.summary.full_duration_s ?? null"
      @analyze="runAnalysis"
      @export-csv="handleExportCsv"
    />

    <DataQualityBanner
      :report="result?.data_quality ?? null"
      :error-payload="errorPayload"
      :current-window-end-s="config.time_end_s"
      :current-sub-offset="config.substance_offset_c"
      :current-bath-offset="config.bath_offset_c"
      @trim-shock="handleTrimShock"
      @apply-ice-offsets="handleApplyIceOffsets"
    />

    <template v-if="result">
      <div class="summary-strip">
        <span>
          Archivo: <strong class="mono">{{ result.summary.filename }}</strong>
          ({{ result.summary.sheet_name }})
        </span>
        <span>
          Muestras limpias: <strong class="mono">{{ result.summary.valid_rows.toLocaleString('es-MX') }}</strong>
          <template v-if="result.summary.discarded_rows > 0">
            ({{ result.summary.discarded_rows.toLocaleString('es-MX') }} descartadas/duplicadas)
          </template>
        </span>
        <span>
          Ventana: <strong class="mono">{{ result.summary.time_window_start_s.toFixed(1) }}s → {{ result.summary.time_window_end_s.toFixed(1) }}s</strong>
          (de {{ result.summary.full_duration_s.toFixed(0) }}s · Δt ≈ {{ result.summary.sample_interval_s.toFixed(2) }}s)
        </span>
        <span class="mono">
          ⚡ {{ result.summary.processing_time_ms.toFixed(0) }} ms
          <strong>{{ result.summary.cache_hit ? '(caché Polars)' : '(lectura disco)' }}</strong>
        </span>
      </div>

      <MetricCards :result="result" />
      <ThermalMainChart
        v-model:break-on-gaps="breakOnGaps"
        :result="result"
        :has-custom-range="hasCustomRange"
        @select-range="handleChartRangeSelected"
        @reset-range="handleResetRange"
      />
      <SecondaryCharts
        :result="result"
        :break-on-gaps="breakOnGaps"
        @select-range="handleChartRangeSelected"
      />
      <DataTablePreview :result="result" />
    </template>

    <section v-else-if="!loading && !errorPayload" class="card empty-state">
      <h3>Sin datos cargados todavía</h3>
      <p>
        Sube un archivo <span class="mono">.xlsx</span>, <span class="mono">.xlsm</span> o <span class="mono">.csv</span> de tu ESP32/Arduino con los dos sensores Pt100 o elige una de las muestras precargadas.
      </p>
    </section>
  </div>
</template>

<script setup lang="ts">
import type { SelectedTimeRange } from '~/composables/useChartRangePicker'
import type {
  AnalysisRequestConfig,
  ExcelInspectResponse,
  SampleFileInfo,
  ThermalAnalysisResponse,
  UnprocessableFileErrorPayload,
} from '~/types/thermal'
import { extractStructuredApiError } from '~/utils/formatters'

const api = useThermalApi()
const { cancelPicking } = useChartRangePicker()

const samples = ref<SampleFileInfo[]>([])
const activeSampleId = ref<string | null>(null)
const activeDatasetId = ref<string | null>(null)
const selectedFile = ref<File | null>(null)
const inspection = ref<ExcelInspectResponse | null>(null)
const result = ref<ThermalAnalysisResponse | null>(null)
const loading = ref(false)
const errorPayload = ref<UnprocessableFileErrorPayload | null>(null)
const breakOnGaps = ref(true)

const config = ref<AnalysisRequestConfig>({
  sheet_name: null,
  time_col: null,
  reading_col: null,
  substance_col: null,
  bath_col: null,
  time_unit: 'auto',
  mode: 'auto',
  smooth_window: 15,
  plateau_slope_threshold_c_per_min: null,
  min_plateau_duration_s: 15,
  time_start_s: null,
  time_end_s: null,
  gap_threshold_s: 10,
  dedup_strategy: 'median',
  reference_temp_c: null,
  substance_offset_c: 0,
  bath_offset_c: 0,
})

const hasCustomRange = computed(
  () => config.value.time_start_s !== null || config.value.time_end_s !== null
)

function isCacheExpiredError(err: unknown): boolean {
  if (!err || typeof err !== 'object') return false
  const anyErr = err as { data?: { detail?: string }; statusCode?: number; status?: number }
  return (
    anyErr.data?.detail === 'DATASET_CACHE_EXPIRED' ||
    (anyErr.statusCode === 404 && anyErr.data?.detail === 'DATASET_CACHE_EXPIRED')
  )
}

function resetPerDatasetOptions() {
  cancelPicking()
  config.value.time_start_s = null
  config.value.time_end_s = null
  config.value.substance_offset_c = 0
  config.value.bath_offset_c = 0
  config.value.plateau_slope_threshold_c_per_min = null
  config.value.mode = 'auto'
}

function applyInspectionDefaults(info: ExcelInspectResponse) {
  inspection.value = info
  activeDatasetId.value = info.dataset_id || null
  config.value.sheet_name = info.selected_sheet
  config.value.time_col = info.suggested_mapping.time_col
  config.value.reading_col = info.suggested_mapping.reading_col
  config.value.substance_col = info.suggested_mapping.substance_col
  config.value.bath_col = info.suggested_mapping.bath_col
  config.value.time_unit = 'auto'
  config.value.smooth_window = info.row_count > 5000 ? 25 : 15
}

async function repopulateCache(): Promise<void> {
  if (!selectedFile.value && !activeSampleId.value) return
  const info = await api.inspectExcel(
    { file: selectedFile.value, sampleId: activeSampleId.value },
    config.value.sheet_name
  )
  activeDatasetId.value = info.dataset_id || null
}

async function handleFileSelect(file: File) {
  errorPayload.value = null
  result.value = null
  loading.value = true
  selectedFile.value = file
  activeSampleId.value = null
  activeDatasetId.value = null
  config.value.reference_temp_c = null
  resetPerDatasetOptions()
  try {
    const info = await api.inspectExcel({ file, sampleId: null })
    applyInspectionDefaults(info)
    await runAnalysis()
  } catch (err) {
    errorPayload.value = extractStructuredApiError(err)
  } finally {
    loading.value = false
  }
}

async function handleSampleSelect(sampleId: string) {
  errorPayload.value = null
  result.value = null
  loading.value = true
  selectedFile.value = null
  activeSampleId.value = sampleId
  activeDatasetId.value = null
  const sampleMeta = samples.value.find((s) => s.id === sampleId)
  config.value.reference_temp_c = sampleMeta?.expected_reference_c ?? null
  resetPerDatasetOptions()
  try {
    const info = await api.inspectExcel({ file: null, sampleId })
    applyInspectionDefaults(info)
    await runAnalysis()
  } catch (err) {
    errorPayload.value = extractStructuredApiError(err)
  } finally {
    loading.value = false
  }
}

async function handleSheetChange(sheetName: string) {
  if (!selectedFile.value && !activeSampleId.value) return
  errorPayload.value = null
  loading.value = true
  activeDatasetId.value = null
  try {
    const info = await api.inspectExcel(
      { file: selectedFile.value, sampleId: activeSampleId.value },
      sheetName
    )
    applyInspectionDefaults(info)
    await runAnalysis()
  } catch (err) {
    errorPayload.value = extractStructuredApiError(err)
  } finally {
    loading.value = false
  }
}

async function runAnalysis() {
  if (!selectedFile.value && !activeSampleId.value && !activeDatasetId.value) return
  errorPayload.value = null
  loading.value = true
  try {
    result.value = await api.analyzeExcel(
      {
        file: selectedFile.value,
        sampleId: activeSampleId.value,
        datasetId: activeDatasetId.value,
      },
      config.value
    )
  } catch (err) {
    if (isCacheExpiredError(err) && (selectedFile.value || activeSampleId.value)) {
      try {
        await repopulateCache()
        result.value = await api.analyzeExcel(
          {
            file: selectedFile.value,
            sampleId: activeSampleId.value,
            datasetId: activeDatasetId.value,
          },
          config.value
        )
        return
      } catch (retryErr) {
        result.value = null
        errorPayload.value = extractStructuredApiError(retryErr)
        return
      }
    }
    result.value = null
    errorPayload.value = extractStructuredApiError(err)
  } finally {
    loading.value = false
  }
}

async function handleChartRangeSelected(range: SelectedTimeRange) {
  config.value.time_start_s = range.start
  config.value.time_end_s = range.end
  await runAnalysis()
}

async function handleResetRange() {
  cancelPicking()
  config.value.time_start_s = null
  config.value.time_end_s = null
  await runAnalysis()
}

async function handleTrimShock(suggestedEndS: number) {
  config.value.time_start_s = 0
  config.value.time_end_s = Math.floor(suggestedEndS)
  await runAnalysis()
}

async function handleApplyIceOffsets(payload: { substanceOffset: number; bathOffset: number }) {
  config.value.substance_offset_c = Number(payload.substanceOffset.toFixed(4))
  config.value.bath_offset_c = Number(payload.bathOffset.toFixed(4))
  await runAnalysis()
}

async function handleExportCsv() {
  if (!selectedFile.value && !activeSampleId.value && !activeDatasetId.value) return
  errorPayload.value = null
  const baseName = (selectedFile.value?.name || inspection.value?.filename || 'analisis').replace(
    /\.[^.]+$/,
    ''
  )
  try {
    await api.exportCsv(
      {
        file: selectedFile.value,
        sampleId: activeSampleId.value,
        datasetId: activeDatasetId.value,
      },
      config.value,
      `${baseName}_limpio_polars.csv`
    )
  } catch (err) {
    if (selectedFile.value || activeSampleId.value) {
      try {
        await repopulateCache()
        await api.exportCsv(
          {
            file: selectedFile.value,
            sampleId: activeSampleId.value,
            datasetId: activeDatasetId.value,
          },
          config.value,
          `${baseName}_limpio_polars.csv`
        )
        return
      } catch (retryErr) {
        errorPayload.value = extractStructuredApiError(retryErr)
        return
      }
    }
    errorPayload.value = extractStructuredApiError(err)
  }
}

onMounted(async () => {
  try {
    samples.value = await api.fetchSamples()
    if (samples.value.length > 0 && samples.value[0]) {
      await handleSampleSelect(samples.value[0].id)
    }
  } catch {
    errorPayload.value = {
      detail: 'No se pudo conectar al backend FastAPI en http://localhost:8000.',
      reasons: ['El servidor backend Python/Polars no respondió al consultar /api/samples.'],
      recommendations: [
        'Inicia el backend desde PowerShell: cd backend; .\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000',
      ],
    }
  }
})
</script>

<style scoped>
.dashboard-stack {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.summary-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  padding: 0.65rem 1rem;
  border-radius: var(--radius-md);
  background: var(--summary-bg);
  color: var(--summary-text);
  font-size: 0.82rem;
}

.empty-state {
  text-align: center;
  padding: 2.5rem 1.5rem;
  color: var(--text-muted);
}

.empty-state h3 {
  margin: 0 0 0.5rem;
  color: var(--text);
}
</style>
