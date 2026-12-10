export type ThermalMode = 'cooling' | 'heating'
export type TimeUnit = 'auto' | 's' | 'ms' | 'min' | 'datetime'
export type DedupStrategy = 'median' | 'first' | 'mean'
export type SupportedFileFormat = 'xlsx' | 'xlsm' | 'xls' | 'csv'
export type QualityGrade = 'excellent' | 'good' | 'warning' | 'poor'

export interface HealthResponse {
  status: string
  python_version: string
  polars_version: string
  cached_datasets?: number
}

export interface SampleFileInfo {
  id: string
  name: string
  filename: string
  mode: ThermalMode
  description: string
  expected_reference_c: number | null
}

export interface ColumnMapping {
  time_col: string | null
  reading_col: string | null
  substance_col: string | null
  bath_col: string | null
}

export interface ExcelInspectResponse {
  dataset_id: string
  filename: string
  file_format: SupportedFileFormat
  sheet_names: string[]
  selected_sheet: string
  columns: string[]
  row_count: number
  suggested_mapping: ColumnMapping
  detected_time_unit: 's' | 'ms' | 'min' | 'datetime'
  preview_rows: Record<string, unknown>[]
}

export interface AnalysisRequestConfig {
  sheet_name: string | null
  time_col: string | null
  reading_col: string | null
  substance_col: string | null
  bath_col: string | null
  time_unit: TimeUnit
  mode: 'auto' | ThermalMode
  smooth_window: number
  plateau_slope_threshold_c_per_min: number | null
  min_plateau_duration_s: number
  time_start_s: number | null
  time_end_s: number | null
  gap_threshold_s: number
  dedup_strategy: DedupStrategy
  reference_temp_c: number | null
  substance_offset_c: number
  bath_offset_c: number
}

export interface ThermalPoint {
  time_s: number
  temperature_c: number
  bath_temp_c: number
  delta_t_c: number
  method: string
  description: string
}

export interface PlateauMetrics {
  detected: boolean
  start_time_s: number | null
  end_time_s: number | null
  duration_s: number | null
  mean_temp_c: number | null
  median_temp_c: number | null
  max_temp_c: number | null
  min_temp_c: number | null
  std_temp_c: number | null
  slope_c_per_min: number | null
  point_count: number
}

export interface SupercoolingMetrics {
  detected: boolean
  min_point: ThermalPoint | null
  recalescence_peak: ThermalPoint | null
  undercooling_delta_c: number | null
}

export interface LatentHeatMetrics {
  newtonian_k_per_s: number | null
  latent_area_c: number | null
  peak_delta_t_c: number | null
  peak_delta_t_time_s: number | null
  mean_delta_t_in_plateau_c: number | null
}

export interface CalibrationEvaluation {
  reference_temp_c: number
  measured_liquidus_c: number | null
  liquidus_error_c: number | null
  measured_plateau_median_c: number | null
  plateau_error_c: number | null
  suggested_offset_c: number | null
}

export interface TimeGapInfo {
  start_time_s: number
  end_time_s: number
  duration_s: number
}

export interface QualityFinding {
  severity: 'info' | 'warning' | 'error'
  code: string
  title: string
  detail: string
  recommendation: string
}

export interface ThermalShockHint {
  detected: boolean
  time_s: number | null
  delta_t_jump_c: number | null
  suggested_end_time_s: number | null
}

export interface IceBathCalibrationHint {
  detected: boolean
  start_time_s: number | null
  end_time_s: number | null
  substance_zero_c: number | null
  bath_zero_c: number | null
  suggested_substance_offset_c: number | null
  suggested_bath_offset_c: number | null
  relative_diff_c: number | null
}

export interface DataQualityReport {
  grade: QualityGrade
  score: number
  summary_text: string
  raw_rows: number
  exact_duplicate_rows_removed: number
  same_timestamp_rows_collapsed: number
  invalid_rows_removed: number
  out_of_window_rows_removed: number
  time_gaps: TimeGapInfo[]
  total_missing_seconds: number
  full_duration_s: number
  thermal_shock: ThermalShockHint
  ice_bath_hint: IceBathCalibrationHint
  findings: QualityFinding[]
  recommendations: string[]
}

export interface UnprocessableFileErrorPayload {
  detail: string
  reasons: string[]
  recommendations: string[]
  diagnostics?: Record<string, unknown>
}

export interface DatasetSummary {
  filename: string
  sheet_name: string
  mode: ThermalMode
  total_rows_raw: number
  valid_rows: number
  discarded_rows: number
  duration_s: number
  full_duration_s: number
  time_window_start_s: number
  time_window_end_s: number
  sample_interval_s: number
  substance_min_c: number
  substance_max_c: number
  bath_min_c: number
  bath_max_c: number
  used_smooth_window: number
  used_slope_threshold_c_per_min: number
  gap_threshold_s: number
  cache_hit: boolean
  processing_time_ms: number
  columns_used: ColumnMapping
}

export interface SeriesPoint {
  time_s: number
  temp_substance: number
  temp_substance_smooth: number
  temp_bath: number
  temp_bath_smooth: number
  delta_t: number
  dt_dt_c_per_min: number
  d2t_dt2: number
  baseline_dt_dt_c_per_min: number
  phase_fraction: number
  in_plateau: boolean
}

export interface ThermalAnalysisResponse {
  summary: DatasetSummary
  plateau: PlateauMetrics
  liquidus: ThermalPoint | null
  solidus: ThermalPoint | null
  supercooling: SupercoolingMetrics
  latent_heat: LatentHeatMetrics
  calibration: CalibrationEvaluation | null
  data_quality: DataQualityReport
  series: SeriesPoint[]
  downsampled: boolean
}
