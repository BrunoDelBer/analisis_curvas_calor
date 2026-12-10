from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Literal

import polars as pl

from app.domain.exceptions import UnprocessableDatasetError
from app.domain.interfaces import CleanedDataset, ColumnMapper
from app.schemas import AnalysisParams, ColumnMapping, TimeGapInfo
from app.services.column_mapper import to_float_expr


class Pt100PolarsCleaner:
    """SRP / DIP: limpia, deduplica por (timestamp, Numero_Lectura) y timestamp,
    recorta ventana temporal y detecta huecos de adquisición usando Polars.
    """

    _DATETIME_FORMATS = (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%d-%m-%Y %H:%M:%S",
        "%H:%M:%S.%f",
        "%H:%M:%S",
        "%M:%S.%f",
        "%M:%S",
    )

    def __init__(
        self,
        column_mapper: ColumnMapper,
        min_valid_temp_c: float = -200.0,
        max_valid_temp_c: float = 850.0,
        min_valid_rows: int = 15,
    ) -> None:
        self._column_mapper = column_mapper
        self._min_valid_temp_c = min_valid_temp_c
        self._max_valid_temp_c = max_valid_temp_c
        self._min_valid_rows = min_valid_rows

    def clean(
        self,
        raw_df: pl.DataFrame,
        sheet_name: str,
        params: AnalysisParams,
    ) -> CleanedDataset:
        suggested = self._column_mapper.suggest_mapping(raw_df.columns)
        col_time = params.time_col or suggested.time_col
        col_reading = params.reading_col if params.reading_col in raw_df.columns else suggested.reading_col
        if col_reading == col_time:
            col_reading = None
        col_sub = params.substance_col or suggested.substance_col
        col_bath = params.bath_col or suggested.bath_col

        self._validate_columns(raw_df.columns, col_time, col_sub, col_bath)
        assert col_time is not None and col_sub is not None and col_bath is not None

        raw_rows = raw_df.height
        time_s_series = self._parse_time_to_seconds(raw_df.get_column(col_time), params.time_unit, raw_df)

        cols_to_build: list[pl.Expr] = [
            time_s_series.alias("time_s"),
            (to_float_expr(col_sub) + float(params.substance_offset_c)).alias("temp_substance"),
            (to_float_expr(col_bath) + float(params.bath_offset_c)).alias("temp_bath"),
        ]
        if col_reading is not None:
            cols_to_build.append(pl.col(col_reading).cast(pl.String).str.strip_chars().alias("_reading_key"))

        parsed = raw_df.with_columns(cols_to_build)

        valid_time_count = int(parsed.filter(pl.col("time_s").is_not_null() & pl.col("time_s").is_finite()).height)
        if valid_time_count == 0:
            raise UnprocessableDatasetError(
                detail=f"No se pudo interpretar ningún valor temporal válido en la columna '{col_time}'.",
                reasons=[
                    f"La columna '{col_time}' no contiene números ni fechas ISO/hora reconocibles.",
                ],
                recommendations=[
                    "Verifica que hayas seleccionado la columna correcta de tiempo/timestamp en el mapeo.",
                    "Usa formatos estándar como ISO ('2026-09-29T12:52:53'), segundos numéricos o milisegundos de ESP32.",
                ],
                diagnostics={"raw_rows": raw_rows, "time_col": col_time, "detected_columns": list(raw_df.columns)},
            )

        valid_df = parsed.filter(
            pl.col("time_s").is_not_null()
            & pl.col("time_s").is_finite()
            & pl.col("temp_substance").is_not_null()
            & pl.col("temp_bath").is_not_null()
            & pl.col("temp_substance").is_between(self._min_valid_temp_c, self._max_valid_temp_c)
            & pl.col("temp_bath").is_between(self._min_valid_temp_c, self._max_valid_temp_c)
        )
        invalid_rows_removed = raw_rows - valid_df.height

        if valid_df.height == 0:
            raise UnprocessableDatasetError(
                detail="Todas las lecturas de temperatura fueron descartadas por ser nulas, no numéricas o fuera del rango físico del Pt100 (−200 °C a 850 °C).",
                reasons=[
                    f"{invalid_rows_removed} de {raw_rows} filas fallaron la validación de rango Pt100 o contenían valores no numéricos.",
                    "Posible desconexión de cable/fallo SPI del módulo MAX31865 (lecturas típicas de error como −242 °C o 988 °C) o mapeo incorrecto de columnas.",
                ],
                recommendations=[
                    "Revisa el cableado de 3/4 hilos de ambos RTD Pt100 y los pines CS del bus SPI en la ESP32.",
                    "Confirma en el selector que las columnas de sustancia y baño María realmente contengan temperaturas en °C.",
                ],
                diagnostics={"raw_rows": raw_rows, "invalid_rows_removed": invalid_rows_removed},
            )

        # Deduplicación nivel 1: eliminar lecturas repetidas donde coincidan (timestamp, Numero_Lectura)
        before_dedup_1 = valid_df.height
        if col_reading is not None:
            # Conservar una sola fila por cada par único (time_s, Numero_Lectura)
            dedup_1 = valid_df.unique(subset=["time_s", "_reading_key"], keep="first", maintain_order=True)
        else:
            dedup_1 = valid_df.unique(
                subset=["time_s", "temp_substance", "temp_bath"],
                keep="first",
                maintain_order=True,
            )
        exact_duplicate_rows_removed = before_dedup_1 - dedup_1.height

        # Deduplicación nivel 2: consolidar cualquier repetición restante en el mismo timestamp
        agg_exprs = self._build_dedup_aggregations(params.dedup_strategy)
        full_cleaned = (
            dedup_1.group_by("time_s", maintain_order=False)
            .agg(agg_exprs)
            .sort("time_s")
            .with_columns(
                (pl.col("time_s") - pl.col("time_s").first()).alias("time_s"),
                (pl.col("temp_substance") - pl.col("temp_bath")).alias("delta_t"),
            )
        )
        same_timestamp_rows_collapsed = dedup_1.height - full_cleaned.height

        if full_cleaned.height < self._min_valid_rows:
            reasons = [
                f"Después de eliminar {exact_duplicate_rows_removed} lecturas repetidas, {same_timestamp_rows_collapsed} duplicados de timestamp y {invalid_rows_removed} filas inválidas, solo quedaron {full_cleaned.height} puntos únicos (mínimo requerido: {self._min_valid_rows})."
            ]
            if full_cleaned.height <= 2 and raw_rows >= 20:
                reasons.append(
                    "El reloj/timestamp del archivo parece congelado en el mismo valor durante casi toda la captura."
                )
            raise UnprocessableDatasetError(
                detail=f"Datos insuficientes tras la limpieza ({full_cleaned.height} puntos únicos válidos).",
                reasons=reasons,
                recommendations=[
                    "Verifica que la columna de tiempo avance correctamente durante el experimento (no un valor fijo repetido).",
                    "Si el ensayo duró pocos segundos, aumenta la duración de adquisición o usa una frecuencia de muestreo mayor (ej. 1 Hz durante varios minutos).",
                ],
                diagnostics={
                    "raw_rows": raw_rows,
                    "valid_rows": full_cleaned.height,
                    "exact_duplicate_rows_removed": exact_duplicate_rows_removed,
                    "same_timestamp_rows_collapsed": same_timestamp_rows_collapsed,
                    "invalid_rows_removed": invalid_rows_removed,
                },
            )

        full_duration_s = float(full_cleaned.get_column("time_s")[-1] - full_cleaned.get_column("time_s")[0])
        if full_duration_s <= 0.0:
            raise UnprocessableDatasetError(
                detail="La duración total del archivo es 0 segundos.",
                reasons=["Todos los registros válidos comparten exactamente el mismo instante temporal."],
                recommendations=[
                    "Asegúrate de exportar el timestamp real o el contador de tiempo de la ESP32 (millis() / segundos)."
                ],
                diagnostics={"raw_rows": raw_rows, "valid_rows": full_cleaned.height},
            )

        full_time_gaps = self._detect_gaps(full_cleaned, params.gap_threshold_s)

        # Recorte opcional de ventana temporal [time_start_s, time_end_s]
        window_df = full_cleaned
        if params.time_start_s is not None or params.time_end_s is not None:
            if (
                params.time_start_s is not None
                and params.time_end_s is not None
                and params.time_end_s <= params.time_start_s
            ):
                raise UnprocessableDatasetError(
                    detail="La ventana temporal configurada es inválida (Tiempo fin debe ser mayor que Tiempo inicio).",
                    reasons=[f"Se especificó inicio={params.time_start_s} s y fin={params.time_end_s} s."],
                    recommendations=["Ajusta 'Tiempo fin (s)' para que sea mayor que 'Tiempo inicio (s)' o restaura el rango completo."],
                )
            cond = pl.lit(True)
            if params.time_start_s is not None:
                cond = cond & (pl.col("time_s") >= float(params.time_start_s))
            if params.time_end_s is not None:
                cond = cond & (pl.col("time_s") <= float(params.time_end_s))
            window_df = full_cleaned.filter(cond)

        out_of_window_rows_removed = full_cleaned.height - window_df.height
        if window_df.height < self._min_valid_rows:
            raise UnprocessableDatasetError(
                detail=f"La ventana temporal seleccionada solo contiene {window_df.height} puntos válidos (mínimo {self._min_valid_rows}).",
                reasons=[
                    f"El archivo tiene {full_cleaned.height} puntos entre 0 s y {full_duration_s:.1f} s, pero el recorte [{params.time_start_s}, {params.time_end_s}] dejó muy pocos datos."
                ],
                recommendations=["Amplía la ventana temporal o haz clic en 'Restaurar rango completo'."],
                diagnostics={"full_valid_rows": full_cleaned.height, "window_rows": window_df.height},
            )

        window_gaps = self._detect_gaps(window_df, params.gap_threshold_s)

        return CleanedDataset(
            frame=window_df,
            full_frame=full_cleaned,
            sheet_name=sheet_name,
            columns_used=ColumnMapping(
                time_col=col_time,
                reading_col=col_reading,
                substance_col=col_sub,
                bath_col=col_bath,
            ),
            total_rows_raw=raw_rows,
            exact_duplicate_rows_removed=exact_duplicate_rows_removed,
            same_timestamp_rows_collapsed=same_timestamp_rows_collapsed,
            invalid_rows_removed=invalid_rows_removed,
            out_of_window_rows_removed=out_of_window_rows_removed,
            time_gaps=window_gaps,
            full_time_gaps=full_time_gaps,
            full_duration_s=round(full_duration_s, 3),
        )

    @staticmethod
    def _build_dedup_aggregations(strategy: Literal["median", "first", "mean"]) -> list[pl.Expr]:
        if strategy == "first":
            return [
                pl.col("temp_substance").first().alias("temp_substance"),
                pl.col("temp_bath").first().alias("temp_bath"),
            ]
        if strategy == "mean":
            return [
                pl.col("temp_substance").mean().alias("temp_substance"),
                pl.col("temp_bath").mean().alias("temp_bath"),
            ]
        return [
            pl.col("temp_substance").median().alias("temp_substance"),
            pl.col("temp_bath").median().alias("temp_bath"),
        ]

    @staticmethod
    def _detect_gaps(df: pl.DataFrame, gap_threshold_s: float) -> list[TimeGapInfo]:
        gap_df = (
            df.select(
                pl.col("time_s").shift(1).alias("start_time_s"),
                pl.col("time_s").alias("end_time_s"),
                pl.col("time_s").diff().alias("duration_s"),
            )
            .filter(pl.col("duration_s") > float(gap_threshold_s))
        )
        return [
            TimeGapInfo(
                start_time_s=round(float(r["start_time_s"]), 3),
                end_time_s=round(float(r["end_time_s"]), 3),
                duration_s=round(float(r["duration_s"]), 3),
            )
            for r in gap_df.to_dicts()
        ]

    @staticmethod
    def _validate_columns(
        available: list[str],
        col_time: str | None,
        col_sub: str | None,
        col_bath: str | None,
    ) -> None:
        missing: list[str] = []
        if not col_time or col_time not in available:
            missing.append(f"Columna de tiempo inválida: '{col_time}'")
        if not col_sub or col_sub not in available:
            missing.append(f"Columna de Pt100 sustancia inválida: '{col_sub}'")
        if not col_bath or col_bath not in available:
            missing.append(f"Columna de Pt100 baño María inválida: '{col_bath}'")
        if col_sub and col_bath and col_sub == col_bath:
            missing.append("Las columnas de Pt100 sustancia y Pt100 baño María no pueden ser la misma.")

        if missing:
            raise UnprocessableDatasetError(
                detail="No se pudieron mapear las columnas obligatorias del experimento.",
                reasons=missing,
                recommendations=[
                    "Verifica que el archivo tenga encabezados claros para tiempo/timestamp, temperatura de la sustancia y temperatura del baño María.",
                    "Usa los selectores de mapeo manual en el panel de carga para elegir la columna correcta de cada sensor.",
                ],
                diagnostics={"detected_columns": list(available)},
            )

    def _parse_time_to_seconds(
        self,
        series: pl.Series,
        unit: Literal["auto", "s", "ms", "min", "datetime"],
        df: pl.DataFrame,
    ) -> pl.Series:
        effective_unit = (
            self._column_mapper.detect_time_unit(df, series.name)
            if unit == "auto"
            else unit
        )
        if effective_unit == "datetime":
            return self._parse_datetime_series(series)

        numeric = df.select(to_float_expr(series.name).alias("t")).get_column("t")
        factor = {"s": 1.0, "ms": 0.001, "min": 60.0}[effective_unit]
        scaled = numeric * factor
        first_valid = scaled.drop_nulls().first()
        return (scaled - first_valid) if first_valid is not None else scaled

    def _parse_datetime_series(self, series: pl.Series) -> pl.Series:
        dtype = series.dtype
        if isinstance(dtype, pl.Datetime):
            ts_us = series.dt.epoch("us").cast(pl.Float64) / 1_000_000.0
            first_valid = ts_us.drop_nulls().first()
            return (ts_us - first_valid) if first_valid is not None else ts_us
        if dtype == pl.Time:
            secs = (
                series.dt.hour().cast(pl.Float64) * 3600.0
                + series.dt.minute().cast(pl.Float64) * 60.0
                + series.dt.second().cast(pl.Float64)
                + series.dt.nanosecond().cast(pl.Float64) / 1e9
            )
            first_valid = secs.drop_nulls().first()
            return (secs - first_valid) if first_valid is not None else secs
        if isinstance(dtype, pl.Duration):
            secs = series.dt.total_milliseconds().cast(pl.Float64) / 1000.0
            first_valid = secs.drop_nulls().first()
            return (secs - first_valid) if first_valid is not None else secs

        # Intento vectorizado ultra rápido en Polars para timestamps ISO (ej. 2026-09-29T12:52:53)
        if dtype == pl.String:
            for iso_fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%.f", "%Y-%m-%d %H:%M:%S%.f"):
                parsed_dt = series.str.strip_chars().str.to_datetime(format=iso_fmt, strict=False)
                if parsed_dt.null_count() < len(series) * 0.5:
                    ts_us = parsed_dt.dt.epoch("us").cast(pl.Float64) / 1_000_000.0
                    first_valid = ts_us.drop_nulls().first()
                    return (ts_us - first_valid) if first_valid is not None else ts_us

        parsed_secs: list[float | None] = []
        base_dt: float | None = None
        for val in series.to_list():
            sec = self._parse_single_timestamp(val)
            if sec is not None and base_dt is None:
                base_dt = sec
            parsed_secs.append((sec - base_dt) if (sec is not None and base_dt is not None) else None)
        return pl.Series("time_s", parsed_secs, dtype=pl.Float64)

    def _parse_single_timestamp(self, val: object) -> float | None:
        if val is None:
            return None
        if isinstance(val, datetime):
            return val.timestamp()
        if isinstance(val, time):
            return val.hour * 3600 + val.minute * 60 + val.second + val.microsecond / 1e6
        if isinstance(val, timedelta):
            return val.total_seconds()

        text = str(val).strip()
        for fmt in self._DATETIME_FORMATS:
            try:
                dt_obj = datetime.strptime(text, fmt)
                if fmt.startswith("%H") or fmt.startswith("%M"):
                    return dt_obj.hour * 3600 + dt_obj.minute * 60 + dt_obj.second + dt_obj.microsecond / 1e6
                return dt_obj.timestamp()
            except ValueError:
                continue
        try:
            return float(text.replace(",", "."))
        except ValueError:
            return None
