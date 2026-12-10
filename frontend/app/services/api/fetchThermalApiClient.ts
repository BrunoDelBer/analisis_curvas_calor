import type { ExcelSourceInput, ThermalApiGateway } from '~/types/contracts'
import type {
  AnalysisRequestConfig,
  ExcelInspectResponse,
  HealthResponse,
  SampleFileInfo,
  ThermalAnalysisResponse,
} from '~/types/thermal'

/**
 * SRP / DIP / LSP: cliente HTTP concreto que implementa los contratos segregados
 * de comunicación con la API FastAPI + Polars.
 */
export class FetchThermalApiClient implements ThermalApiGateway {
  readonly baseUrl: string

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/$/, '')
  }

  private buildFormData(
    source: ExcelSourceInput,
    params?: Partial<AnalysisRequestConfig>,
    preferCache = false
  ): FormData {
    const fd = new FormData()
    if (preferCache && source.datasetId) {
      fd.append('dataset_id', source.datasetId)
    } else if (source.file) {
      fd.append('file', source.file)
    } else if (source.sampleId) {
      fd.append('sample_id', source.sampleId)
    } else if (source.datasetId) {
      fd.append('dataset_id', source.datasetId)
    }

    if (params) {
      if (params.sheet_name) fd.append('sheet_name', params.sheet_name)
      if (params.time_col) fd.append('time_col', params.time_col)
      if (params.reading_col) fd.append('reading_col', params.reading_col)
      if (params.substance_col) fd.append('substance_col', params.substance_col)
      if (params.bath_col) fd.append('bath_col', params.bath_col)
      if (params.time_unit) fd.append('time_unit', params.time_unit)
      if (params.mode) fd.append('mode', params.mode)
      if (params.smooth_window !== undefined) {
        fd.append('smooth_window', String(params.smooth_window))
      }
      if (
        params.plateau_slope_threshold_c_per_min !== null &&
        params.plateau_slope_threshold_c_per_min !== undefined
      ) {
        fd.append(
          'plateau_slope_threshold_c_per_min',
          String(params.plateau_slope_threshold_c_per_min)
        )
      }
      if (params.min_plateau_duration_s !== undefined) {
        fd.append('min_plateau_duration_s', String(params.min_plateau_duration_s))
      }
      if (params.time_start_s !== null && params.time_start_s !== undefined) {
        fd.append('time_start_s', String(params.time_start_s))
      }
      if (params.time_end_s !== null && params.time_end_s !== undefined) {
        fd.append('time_end_s', String(params.time_end_s))
      }
      if (params.gap_threshold_s !== undefined) {
        fd.append('gap_threshold_s', String(params.gap_threshold_s))
      }
      if (params.dedup_strategy) {
        fd.append('dedup_strategy', params.dedup_strategy)
      }
      if (params.reference_temp_c !== null && params.reference_temp_c !== undefined) {
        fd.append('reference_temp_c', String(params.reference_temp_c))
      }
      if (params.substance_offset_c !== undefined) {
        fd.append('substance_offset_c', String(params.substance_offset_c))
      }
      if (params.bath_offset_c !== undefined) {
        fd.append('bath_offset_c', String(params.bath_offset_c))
      }
    }
    return fd
  }

  async fetchHealth(): Promise<HealthResponse> {
    return await $fetch<HealthResponse>(`${this.baseUrl}/api/health`)
  }

  async fetchSamples(): Promise<SampleFileInfo[]> {
    return await $fetch<SampleFileInfo[]>(`${this.baseUrl}/api/samples`)
  }

  async inspectExcel(
    source: ExcelSourceInput,
    sheetName?: string | null
  ): Promise<ExcelInspectResponse> {
    const fd = this.buildFormData(source, { sheet_name: sheetName ?? null })
    return await $fetch<ExcelInspectResponse>(`${this.baseUrl}/api/excel/inspect`, {
      method: 'POST',
      body: fd,
    })
  }

  async analyzeExcel(
    source: ExcelSourceInput,
    params: AnalysisRequestConfig
  ): Promise<ThermalAnalysisResponse> {
    const fd = this.buildFormData(source, params, true)
    return await $fetch<ThermalAnalysisResponse>(`${this.baseUrl}/api/excel/analyze`, {
      method: 'POST',
      body: fd,
    })
  }

  async exportCsv(
    source: ExcelSourceInput,
    params: AnalysisRequestConfig,
    downloadName: string
  ): Promise<void> {
    const fd = this.buildFormData(source, params, true)
    const response = await fetch(`${this.baseUrl}/api/excel/export-csv`, {
      method: 'POST',
      body: fd,
    })
    if (!response.ok) {
      throw new Error('No se pudo exportar el archivo CSV desde Polars.')
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = downloadName
    document.body.appendChild(anchor)
    anchor.click()
    anchor.remove()
    URL.revokeObjectURL(url)
  }
}
