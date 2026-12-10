from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    python_version: str
    polars_version: str
    cached_datasets: int = 0


class SampleFileInfo(BaseModel):
    id: str
    name: str
    filename: str
    mode: Literal["cooling", "heating"]
    description: str
    expected_reference_c: float | None = None


class ColumnMapping(BaseModel):
    time_col: str | None = None
    reading_col: str | None = None
    substance_col: str | None = None
    bath_col: str | None = None


class ExcelInspectResponse(BaseModel):
    dataset_id: str
    filename: str
    file_format: Literal["xlsx", "xlsm", "xls", "csv"]
    sheet_names: list[str]
    selected_sheet: str
    columns: list[str]
    row_count: int
    suggested_mapping: ColumnMapping
    detected_time_unit: Literal["s", "ms", "min", "datetime"]
    preview_rows: list[dict[str, Any]]


class AnalysisParams(BaseModel):
    sheet_name: str | None = None
    time_col: str | None = None
    reading_col: str | None = None
    substance_col: str | None = None
    bath_col: str | None = None
    time_unit: Literal["auto", "s", "ms", "min", "datetime"] = "auto"
    mode: Literal["auto", "cooling", "heating"] = "auto"
    smooth_window: int = Field(default=15, ge=5, le=151)
    plateau_slope_threshold_c_per_min: float | None = Field(default=None, gt=0.0, le=30.0)
    min_plateau_duration_s: float = Field(default=15.0, ge=2.0, le=3600.0)
    time_start_s: float | None = Field(default=None, ge=0.0)
    time_end_s: float | None = Field(default=None, ge=0.0)
    gap_threshold_s: float = Field(default=10.0, ge=2.0, le=600.0)
    dedup_strategy: Literal["median", "first", "mean"] = "median"
    reference_temp_c: float | None = None
    substance_offset_c: float = 0.0
    bath_offset_c: float = 0.0
    max_chart_points: int = Field(default=2500, ge=200, le=20000)


class ThermalPoint(BaseModel):
    time_s: float
    temperature_c: float
    bath_temp_c: float
    delta_t_c: float
    method: str
    description: str


class PlateauMetrics(BaseModel):
    detected: bool
    start_time_s: float | None = None
    end_time_s: float | None = None
    duration_s: float | None = None
    mean_temp_c: float | None = None
    median_temp_c: float | None = None
    max_temp_c: float | None = None
    min_temp_c: float | None = None
    std_temp_c: float | None = None
    slope_c_per_min: float | None = None
    point_count: int = 0


class SupercoolingMetrics(BaseModel):
    detected: bool
    min_point: ThermalPoint | None = None
    recalescence_peak: ThermalPoint | None = None
    undercooling_delta_c: float | None = None


class LatentHeatMetrics(BaseModel):
    newtonian_k_per_s: float | None = None
    latent_area_c: float | None = None
    peak_delta_t_c: float | None = None
    peak_delta_t_time_s: float | None = None
    mean_delta_t_in_plateau_c: float | None = None


class CalibrationEvaluation(BaseModel):
    reference_temp_c: float
    measured_liquidus_c: float | None = None
    liquidus_error_c: float | None = None
    measured_plateau_median_c: float | None = None
    plateau_error_c: float | None = None
    suggested_offset_c: float | None = None


class TimeGapInfo(BaseModel):
    start_time_s: float
    end_time_s: float
    duration_s: float


class QualityFinding(BaseModel):
    severity: Literal["info", "warning", "error"]
    code: str
    title: str
    detail: str
    recommendation: str


class ThermalShockHint(BaseModel):
    detected: bool
    time_s: float | None = None
    delta_t_jump_c: float | None = None
    suggested_end_time_s: float | None = None


class IceBathCalibrationHint(BaseModel):
    detected: bool
    start_time_s: float | None = None
    end_time_s: float | None = None
    substance_zero_c: float | None = None
    bath_zero_c: float | None = None
    suggested_substance_offset_c: float | None = None
    suggested_bath_offset_c: float | None = None
    relative_diff_c: float | None = None


class DataQualityReport(BaseModel):
    grade: Literal["excellent", "good", "warning", "poor"]
    score: int = Field(ge=0, le=100)
    summary_text: str
    raw_rows: int
    exact_duplicate_rows_removed: int
    same_timestamp_rows_collapsed: int
    invalid_rows_removed: int
    out_of_window_rows_removed: int
    time_gaps: list[TimeGapInfo]
    total_missing_seconds: float
    full_duration_s: float
    thermal_shock: ThermalShockHint
    ice_bath_hint: IceBathCalibrationHint
    findings: list[QualityFinding]
    recommendations: list[str]


class UnprocessableFileResponse(BaseModel):
    detail: str
    reasons: list[str]
    recommendations: list[str]
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class DatasetSummary(BaseModel):
    filename: str
    sheet_name: str
    mode: Literal["cooling", "heating"]
    total_rows_raw: int
    valid_rows: int
    discarded_rows: int
    duration_s: float
    full_duration_s: float
    time_window_start_s: float
    time_window_end_s: float
    sample_interval_s: float
    substance_min_c: float
    substance_max_c: float
    bath_min_c: float
    bath_max_c: float
    used_smooth_window: int
    used_slope_threshold_c_per_min: float
    gap_threshold_s: float
    cache_hit: bool = False
    processing_time_ms: float = 0.0
    columns_used: ColumnMapping


class SeriesPoint(BaseModel):
    time_s: float
    temp_substance: float
    temp_substance_smooth: float
    temp_bath: float
    temp_bath_smooth: float
    delta_t: float
    dt_dt_c_per_min: float
    d2t_dt2: float
    baseline_dt_dt_c_per_min: float
    phase_fraction: float
    in_plateau: bool


class ThermalAnalysisResponse(BaseModel):
    summary: DatasetSummary
    plateau: PlateauMetrics
    liquidus: ThermalPoint | None = None
    solidus: ThermalPoint | None = None
    supercooling: SupercoolingMetrics
    latent_heat: LatentHeatMetrics
    calibration: CalibrationEvaluation | None = None
    data_quality: DataQualityReport
    series: list[SeriesPoint]
    downsampled: bool = False
