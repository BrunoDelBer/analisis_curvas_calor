from __future__ import annotations

import time as pytime
from datetime import datetime, time
from typing import Any, Literal

import numpy as np
import polars as pl

from app.domain.interfaces import (
    CachedTableEntry,
    CalibrationEvaluator,
    ColumnMapper,
    DataExporter,
    DataQualityAnalyzer,
    DatasetCacheRepository,
    ExcelSource,
    LatentHeatEstimator,
    PhaseEventStrategy,
    PlateauDetector,
    RegimeClassifier,
    SignalProcessor,
    TabularDataReader,
    ThermalDataCleaner,
)
from app.infrastructure.tabular_reader_registry import detect_file_format
from app.schemas import (
    AnalysisParams,
    DatasetSummary,
    ExcelInspectResponse,
    SeriesPoint,
    ThermalAnalysisResponse,
)


class ExcelInspectionService:
    """SRP / DIP: inspecciona estructura, hojas, vista previa y cachea el DataFrame Polars."""

    def __init__(
        self,
        reader: TabularDataReader,
        column_mapper: ColumnMapper,
        dataset_cache: DatasetCacheRepository | None = None,
        preview_limit: int = 10,
    ) -> None:
        self._reader = reader
        self._column_mapper = column_mapper
        self._dataset_cache = dataset_cache
        self._preview_limit = preview_limit

    def inspect(
        self,
        source: ExcelSource,
        filename: str,
        sheet_name: str | None = None,
    ) -> ExcelInspectResponse:
        df, sheet_names, selected_sheet = self._reader.read_table(
            source,
            sheet_name=sheet_name,
            filename=filename,
        )
        mapping = self._column_mapper.suggest_mapping(df.columns)
        detected_unit = self._column_mapper.detect_time_unit(df, mapping.time_col)
        file_format = detect_file_format(source, filename=filename)

        dataset_id = ""
        if self._dataset_cache is not None:
            entry = self._dataset_cache.put(
                filename=filename,
                file_format=file_format,
                sheet_names=sheet_names,
                selected_sheet=selected_sheet,
                frame=df,
            )
            dataset_id = entry.dataset_id

        preview_rows: list[dict[str, Any]] = []
        for row in df.head(self._preview_limit).to_dicts():
            clean_row: dict[str, Any] = {}
            for key, value in row.items():
                if isinstance(value, (datetime, time)):
                    clean_row[key] = value.isoformat()
                elif isinstance(value, float) and (value != value):
                    clean_row[key] = None
                else:
                    clean_row[key] = value
            preview_rows.append(clean_row)

        return ExcelInspectResponse(
            dataset_id=dataset_id,
            filename=filename,
            file_format=file_format,
            sheet_names=sheet_names,
            selected_sheet=selected_sheet,
            columns=list(df.columns),
            row_count=df.height,
            suggested_mapping=mapping,
            detected_time_unit=detected_unit,
            preview_rows=preview_rows,
        )


class ThermalAnalysisService:
    """SRP / OCP / DIP: orquesta el análisis térmico delegando cada etapa a contratos abstractos."""

    def __init__(
        self,
        reader: TabularDataReader,
        cleaner: ThermalDataCleaner,
        signal_processor: SignalProcessor,
        regime_classifier: RegimeClassifier,
        plateau_detector: PlateauDetector,
        phase_strategies: dict[Literal["cooling", "heating"], PhaseEventStrategy],
        latent_heat_estimator: LatentHeatEstimator,
        calibration_evaluator: CalibrationEvaluator,
        quality_analyzer: DataQualityAnalyzer,
        exporter: DataExporter,
    ) -> None:
        self._reader = reader
        self._cleaner = cleaner
        self._signal_processor = signal_processor
        self._regime_classifier = regime_classifier
        self._plateau_detector = plateau_detector
        self._phase_strategies = phase_strategies
        self._latent_heat_estimator = latent_heat_estimator
        self._calibration_evaluator = calibration_evaluator
        self._quality_analyzer = quality_analyzer
        self._exporter = exporter

    def analyze(
        self,
        source: ExcelSource | None,
        filename: str,
        params: AnalysisParams,
        cached_entry: CachedTableEntry | None = None,
    ) -> tuple[ThermalAnalysisResponse, pl.DataFrame]:
        started = pytime.perf_counter()

        if cached_entry is not None:
            raw_df = cached_entry.frame
            selected_sheet = cached_entry.selected_sheet
            effective_filename = cached_entry.filename
            cache_hit = True
        else:
            if source is None:
                raise ValueError("Se requiere una fuente de datos o una entrada en caché válida.")
            raw_df, _, selected_sheet = self._reader.read_table(
                source,
                sheet_name=params.sheet_name,
                filename=filename,
            )
            effective_filename = filename
            cache_hit = False

        cleaned = self._cleaner.clean(raw_df, selected_sheet, params)
        signals = self._signal_processor.process(
            cleaned.frame,
            params.smooth_window,
            gap_threshold_s=params.gap_threshold_s,
        )
        mode = self._regime_classifier.classify(signals, params.mode)

        strategy = self._phase_strategies.get(mode)
        if strategy is None:
            raise ValueError(f"No existe una estrategia registrada para el régimen '{mode}'.")

        plateau_bounds = self._plateau_detector.detect(signals, params)
        events = strategy.extract_events(signals, plateau_bounds)
        latent_result = self._latent_heat_estimator.estimate(signals, events, mode)
        calibration = self._calibration_evaluator.evaluate(
            params.reference_temp_c,
            events.liquidus,
            events.plateau,
        )
        data_quality = self._quality_analyzer.analyze(cleaned, signals, events, params)

        enriched_df = cleaned.frame.with_columns(
            pl.Series("temp_substance_smooth", np.round(signals.t_sub_smooth, 4)),
            pl.Series("temp_bath_smooth", np.round(signals.t_bath_smooth, 4)),
            pl.Series("dt_dt_c_per_min", np.round(signals.dt_dt_min, 5)),
            pl.Series("d2t_dt2", np.round(signals.d2t_dt2, 6)),
            pl.Series("baseline_dt_dt_c_per_min", np.round(latent_result.baseline_dt_dt_min, 5)),
            pl.Series("phase_fraction", np.round(latent_result.phase_fraction, 4)),
            pl.Series("in_plateau", events.in_plateau),
        )

        # Preservar índices exactos de eventos críticos y bordes de huecos temporales en el downsampling
        must_keep = set(events.key_indices)
        for gap_idx in signals.gap_indices:
            must_keep.add(max(0, gap_idx - 1))
            must_keep.add(gap_idx)

        n = cleaned.frame.height
        selected_idx = self._select_downsample_indices(n, params.max_chart_points, must_keep)
        downsampled = len(selected_idx) < n
        chart_df = enriched_df[selected_idx.tolist()]

        series = [
            SeriesPoint(
                time_s=round(float(r["time_s"]), 3),
                temp_substance=round(float(r["temp_substance"]), 4),
                temp_substance_smooth=round(float(r["temp_substance_smooth"]), 4),
                temp_bath=round(float(r["temp_bath"]), 4),
                temp_bath_smooth=round(float(r["temp_bath_smooth"]), 4),
                delta_t=round(float(r["delta_t"]), 4),
                dt_dt_c_per_min=round(float(r["dt_dt_c_per_min"]), 4),
                d2t_dt2=round(float(r["d2t_dt2"]), 6),
                baseline_dt_dt_c_per_min=round(float(r["baseline_dt_dt_c_per_min"]), 4),
                phase_fraction=round(float(r["phase_fraction"]), 4),
                in_plateau=bool(r["in_plateau"]),
            )
            for r in chart_df.to_dicts()
        ]

        stats = enriched_df.select(
            pl.col("temp_substance").min().alias("sub_min"),
            pl.col("temp_substance").max().alias("sub_max"),
            pl.col("temp_bath").min().alias("bath_min"),
            pl.col("temp_bath").max().alias("bath_max"),
        ).to_dicts()[0]

        elapsed_ms = round((pytime.perf_counter() - started) * 1000.0, 2)

        summary = DatasetSummary(
            filename=effective_filename,
            sheet_name=cleaned.sheet_name,
            mode=mode,
            total_rows_raw=cleaned.total_rows_raw,
            valid_rows=n,
            discarded_rows=max(0, cleaned.total_rows_raw - n),
            duration_s=round(float(signals.time_s[-1] - signals.time_s[0]), 3),
            full_duration_s=cleaned.full_duration_s,
            time_window_start_s=round(float(signals.time_s[0]), 3),
            time_window_end_s=round(float(signals.time_s[-1]), 3),
            sample_interval_s=round(signals.dt_s, 4),
            substance_min_c=round(float(stats["sub_min"]), 3),
            substance_max_c=round(float(stats["sub_max"]), 3),
            bath_min_c=round(float(stats["bath_min"]), 3),
            bath_max_c=round(float(stats["bath_max"]), 3),
            used_smooth_window=signals.used_smooth_window,
            used_slope_threshold_c_per_min=plateau_bounds.used_slope_threshold_c_per_min,
            gap_threshold_s=params.gap_threshold_s,
            cache_hit=cache_hit,
            processing_time_ms=elapsed_ms,
            columns_used=cleaned.columns_used,
        )

        response = ThermalAnalysisResponse(
            summary=summary,
            plateau=events.plateau,
            liquidus=events.liquidus,
            solidus=events.solidus,
            supercooling=events.supercooling,
            latent_heat=latent_result.metrics,
            calibration=calibration,
            data_quality=data_quality,
            series=series,
            downsampled=downsampled,
        )
        return response, enriched_df

    def export_analyzed(
        self,
        source: ExcelSource | None,
        filename: str,
        params: AnalysisParams,
        cached_entry: CachedTableEntry | None = None,
    ) -> tuple[bytes, str, str]:
        _, enriched_df = self.analyze(source, filename, params, cached_entry=cached_entry)
        payload = self._exporter.export(enriched_df)
        return payload, self._exporter.media_type, self._exporter.file_extension

    @staticmethod
    def _select_downsample_indices(n: int, max_points: int, must_keep: set[int]) -> np.ndarray:
        if n <= max_points:
            return np.arange(n, dtype=int)
        base = np.linspace(0, n - 1, max_points, dtype=int)
        combined = np.unique(np.concatenate([base, np.array(sorted(must_keep), dtype=int)]))
        return combined[(combined >= 0) & (combined < n)]
