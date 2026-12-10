from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import numpy as np
import polars as pl

from app.schemas import (
    AnalysisParams,
    CalibrationEvaluation,
    ColumnMapping,
    DataQualityReport,
    LatentHeatMetrics,
    PlateauMetrics,
    SampleFileInfo,
    SupercoolingMetrics,
    ThermalPoint,
    TimeGapInfo,
)

ExcelSource = bytes | Path


@dataclass
class CachedTableEntry:
    dataset_id: str
    filename: str
    file_format: Literal["xlsx", "xlsm", "xls", "csv"]
    sheet_names: list[str]
    selected_sheet: str
    frame: pl.DataFrame
    created_at: float
    last_accessed_at: float


@dataclass(frozen=True)
class CleanedDataset:
    frame: pl.DataFrame
    full_frame: pl.DataFrame
    sheet_name: str
    columns_used: ColumnMapping
    total_rows_raw: int
    exact_duplicate_rows_removed: int
    same_timestamp_rows_collapsed: int
    invalid_rows_removed: int
    out_of_window_rows_removed: int
    time_gaps: list[TimeGapInfo]
    full_time_gaps: list[TimeGapInfo]
    full_duration_s: float


@dataclass(frozen=True)
class ProcessedSignals:
    time_s: np.ndarray
    t_sub: np.ndarray
    t_bath: np.ndarray
    delta_t: np.ndarray
    t_sub_smooth: np.ndarray
    t_bath_smooth: np.ndarray
    dt_dt_s: np.ndarray
    dt_dt_min: np.ndarray
    d2t_dt2: np.ndarray
    bath_dt_dt_min: np.ndarray
    dt_s: float
    used_smooth_window: int
    gap_indices: list[int]


@dataclass(frozen=True)
class PlateauDetectionResult:
    detected: bool
    start_idx: int | None
    end_idx: int | None
    used_slope_threshold_c_per_min: float


@dataclass(frozen=True)
class PhaseEventsResult:
    plateau: PlateauMetrics
    liquidus: ThermalPoint | None
    solidus: ThermalPoint | None
    supercooling: SupercoolingMetrics
    in_plateau: np.ndarray
    trans_start_idx: int
    trans_end_idx: int
    key_indices: set[int]


@dataclass(frozen=True)
class LatentHeatResult:
    metrics: LatentHeatMetrics
    baseline_dt_dt_min: np.ndarray
    phase_fraction: np.ndarray


# --- ISP: Interfaces pequeñas y segregadas por responsabilidad ---


class TabularDataReader(Protocol):
    """Responsabilidad única: leer tablas y hojas desde un archivo origen (.xlsx, .xlsm, .xls, .csv)."""

    def list_sheets(self, source: ExcelSource, filename: str | None = None) -> list[str]: ...

    def read_table(
        self,
        source: ExcelSource,
        sheet_name: str | None = None,
        filename: str | None = None,
    ) -> tuple[pl.DataFrame, list[str], str]: ...


class SampleCatalogRepository(Protocol):
    """Responsabilidad única: consultar y resolver muestras precargadas."""

    def list_samples(self) -> list[SampleFileInfo]: ...

    def resolve_sample(self, sample_id: str) -> tuple[Path, str]: ...


class ColumnMapper(Protocol):
    """Responsabilidad única: detectar columnas y unidad temporal."""

    def suggest_mapping(self, columns: list[str]) -> ColumnMapping: ...

    def detect_time_unit(
        self,
        df: pl.DataFrame,
        time_col: str | None,
    ) -> Literal["s", "ms", "min", "datetime"]: ...


class ThermalDataCleaner(Protocol):
    """Responsabilidad única: limpiar, deduplicar, recortar y detectar huecos en Polars."""

    def clean(
        self,
        raw_df: pl.DataFrame,
        sheet_name: str,
        params: AnalysisParams,
    ) -> CleanedDataset: ...


class SignalProcessor(Protocol):
    """Responsabilidad única: suavizar señales y calcular derivadas respetando huecos temporales."""

    def process(
        self,
        df: pl.DataFrame,
        smooth_window: int,
        gap_threshold_s: float = 10.0,
    ) -> ProcessedSignals: ...


class RegimeClassifier(Protocol):
    """Responsabilidad única: determinar si la curva es enfriamiento o calentamiento."""

    def classify(
        self,
        signals: ProcessedSignals,
        requested_mode: Literal["auto", "cooling", "heating"],
    ) -> Literal["cooling", "heating"]: ...


class PlateauDetector(Protocol):
    """Responsabilidad única: ubicar la zona temporal del plateau usando ambos Pt100."""

    def detect(
        self,
        signals: ProcessedSignals,
        params: AnalysisParams,
    ) -> PlateauDetectionResult: ...


class PhaseEventStrategy(Protocol):
    """OCP / LSP: estrategia polimórfica para extraer eventos críticos de un régimen."""

    mode: Literal["cooling", "heating"]

    def extract_events(
        self,
        signals: ProcessedSignals,
        plateau_bounds: PlateauDetectionResult,
    ) -> PhaseEventsResult: ...


class LatentHeatEstimator(Protocol):
    """Responsabilidad única: estimar línea base newtoniana, calor latente y fracción de fase."""

    def estimate(
        self,
        signals: ProcessedSignals,
        events: PhaseEventsResult,
        mode: Literal["cooling", "heating"],
    ) -> LatentHeatResult: ...


class CalibrationEvaluator(Protocol):
    """Responsabilidad única: evaluar error de calibración Pt100 frente a T_ref."""

    def evaluate(
        self,
        reference_temp_c: float | None,
        liquidus: ThermalPoint | None,
        plateau: PlateauMetrics,
    ) -> CalibrationEvaluation | None: ...


class DataQualityAnalyzer(Protocol):
    """Responsabilidad única: diagnosticar calidad del archivo, choques térmicos, baño de hielo y recomendaciones."""

    def analyze(
        self,
        cleaned: CleanedDataset,
        signals: ProcessedSignals,
        events: PhaseEventsResult,
        params: AnalysisParams,
    ) -> DataQualityReport: ...


class DataExporter(Protocol):
    """OCP: contrato extensible para exportar resultados procesados (CSV, Parquet, etc.)."""

    media_type: str
    file_extension: str

    def export(self, enriched_df: pl.DataFrame) -> bytes: ...


class DatasetCacheRepository(Protocol):
    """ISP / DIP: contrato de caché temporal de DataFrames Polars ya leídos."""

    def put(
        self,
        filename: str,
        file_format: Literal["xlsx", "xlsm", "xls", "csv"],
        sheet_names: list[str],
        selected_sheet: str,
        frame: pl.DataFrame,
    ) -> CachedTableEntry: ...

    def get(
        self,
        dataset_id: str,
        sheet_name: str | None = None,
    ) -> CachedTableEntry | None: ...

    def delete(self, dataset_id: str) -> None: ...

    def size(self) -> int: ...
