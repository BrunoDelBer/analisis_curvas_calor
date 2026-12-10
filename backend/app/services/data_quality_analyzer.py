from __future__ import annotations

import numpy as np
import polars as pl

from app.domain.interfaces import CleanedDataset, PhaseEventsResult, ProcessedSignals
from app.schemas import (
    AnalysisParams,
    DataQualityReport,
    IceBathCalibrationHint,
    QualityFinding,
    ThermalShockHint,
)


class ThermalDataQualityAnalyzer:
    """SRP: evalúa la calidad del archivo, detecta choques térmicos / baño de hielo
    y genera hallazgos y recomendaciones concretas para mejorar el análisis y futuras capturas.
    """

    def analyze(
        self,
        cleaned: CleanedDataset,
        signals: ProcessedSignals,
        events: PhaseEventsResult,
        params: AnalysisParams,
    ) -> DataQualityReport:
        findings: list[QualityFinding] = []
        recommendations: list[str] = []
        score = 100

        raw_rows = cleaned.total_rows_raw
        dup_total = cleaned.exact_duplicate_rows_removed + cleaned.same_timestamp_rows_collapsed
        dup_ratio = (dup_total / raw_rows) if raw_rows > 0 else 0.0

        # 1. Duplicados
        if dup_total > 0:
            pct = dup_ratio * 100.0
            severity = "warning" if pct >= 5.0 else "info"
            if pct >= 50.0:
                score -= 22
            elif pct >= 5.0:
                score -= 10
            else:
                score -= 3

            rec_dup = (
                "En Arduino/ESP32 envía solo 1 lectura por intervalo con millis() y guarda en .csv directo "
                "en lugar de una macro VBA (.xlsm) que repite filas mientras espera el puerto serial."
            )
            findings.append(
                QualityFinding(
                    severity=severity,
                    code="DUPLICATE_READINGS",
                    title=f"Se limpiaron {dup_total:,} lecturas repetidas ({pct:.1f} % del archivo)",
                    detail=(
                        f"Se eliminaron {cleaned.exact_duplicate_rows_removed:,} duplicados por par "
                        f"(timestamp, {cleaned.columns_used.reading_col or 'lectura'}) y se consolidaron "
                        f"{cleaned.same_timestamp_rows_collapsed:,} repeticiones adicionales del mismo segundo "
                        f"usando '{params.dedup_strategy}'."
                    ),
                    recommendation=rec_dup,
                )
            )
            if pct >= 5.0:
                recommendations.append(rec_dup)

        # 2. Lecturas inválidas / fuera de rango Pt100
        if cleaned.invalid_rows_removed > 0:
            inv_pct = (cleaned.invalid_rows_removed / raw_rows) * 100.0 if raw_rows > 0 else 0.0
            severity = "warning" if inv_pct >= 2.0 else "info"
            score -= 15 if inv_pct >= 10.0 else (6 if inv_pct >= 2.0 else 2)
            rec_inv = (
                "Revisa conexiones de 3/4 hilos de los Pt100 y los pines SPI/CS de los módulos MAX31865 "
                "para evitar lecturas NaN o fuera de rango (−200 °C a 850 °C)."
            )
            findings.append(
                QualityFinding(
                    severity=severity,
                    code="INVALID_PT100_READINGS",
                    title=f"{cleaned.invalid_rows_removed:,} filas inválidas o fuera de rango Pt100 descartadas",
                    detail=f"Representan el {inv_pct:.2f} % del archivo original (nulos, texto no numérico o fallos de sensor).",
                    recommendation=rec_inv,
                )
            )
            if inv_pct >= 2.0:
                recommendations.append(rec_inv)

        # 3. Huecos temporales (time gaps) en la ventana activa
        total_missing_s = round(sum(g.duration_s for g in cleaned.time_gaps), 2)
        if cleaned.time_gaps:
            max_gap = max(g.duration_s for g in cleaned.time_gaps)
            window_dur = max(1.0, float(signals.time_s[-1] - signals.time_s[0]))
            missing_pct = min(100.0, (total_missing_s / window_dur) * 100.0)
            score -= 22 if missing_pct >= 25.0 else (12 if len(cleaned.time_gaps) >= 3 else 6)

            plateau_affected = False
            if events.plateau.detected and events.plateau.start_time_s is not None and events.plateau.end_time_s is not None:
                for g in cleaned.time_gaps:
                    if g.end_time_s >= events.plateau.start_time_s and g.start_time_s <= events.plateau.end_time_s:
                        plateau_affected = True
                        break

            extra_msg = (
                " Algunos cortes caen dentro de la zona del plateau; el algoritmo los puenteó para conservar la meseta."
                if plateau_affected
                else ""
            )
            rec_gap = (
                "Evita pausas del logger/Excel durante el ensayo (guarda a .csv o tarjeta SD) para tener muestreo "
                "continuo de 1 Hz sin cortes; en la gráfica los huecos se muestran interrumpidos para no inventar datos."
            )
            findings.append(
                QualityFinding(
                    severity="warning",
                    code="TIME_GAPS",
                    title=f"Se detectaron {len(cleaned.time_gaps)} huecos de adquisición ({total_missing_s:.0f} s faltantes)",
                    detail=(
                        f"Cortes > {params.gap_threshold_s:.0f} s (mayor corte: {max_gap:.0f} s, "
                        f"~{missing_pct:.1f} % del lapso analizado).{extra_msg}"
                    ),
                    recommendation=rec_gap,
                )
            )
            recommendations.append(rec_gap)

        # 4. Detección de choque térmico (ej. traslado a baño de hielo al final del archivo completo)
        thermal_shock = self._detect_thermal_shock(cleaned.full_frame)
        if thermal_shock.detected and thermal_shock.time_s is not None:
            # Solo advertir si el choque sigue incluido dentro de la ventana actual
            window_end = float(signals.time_s[-1])
            if thermal_shock.time_s <= window_end:
                score -= 12
                rec_shock = (
                    f"Recorta el análisis antes de t = {thermal_shock.suggested_end_time_s:.0f} s para aislar la curva "
                    "de cambio de fase y evitar que el choque térmico distorsione ΔT y la constante newtoniana."
                )
                findings.append(
                    QualityFinding(
                        severity="warning",
                        code="THERMAL_SHOCK_DETECTED",
                        title=f"Choque térmico abrupto detectado en t = {thermal_shock.time_s:.0f} s",
                        detail=(
                            f"El baño María sufrió un cambio súbito generando ΔT = {thermal_shock.delta_t_jump_c:+.2f} °C "
                            "(típico al mover los sensores a un baño de hielo o sacar la muestra)."
                        ),
                        recommendation=rec_shock,
                    )
                )
                recommendations.append(rec_shock)

        # 5. Detección de baño de hielo (~0 °C) en el archivo completo para sugerir offsets de calibración Pt100
        ice_bath_hint = self._detect_ice_bath_zero(cleaned.full_frame)
        if ice_bath_hint.detected and ice_bath_hint.substance_zero_c is not None and ice_bath_hint.bath_zero_c is not None:
            offsets_already_applied = abs(params.substance_offset_c) > 0.01 or abs(params.bath_offset_c) > 0.01
            if not offsets_already_applied and (
                abs(ice_bath_hint.substance_zero_c) >= 0.05 or abs(ice_bath_hint.bath_zero_c) >= 0.05
            ):
                rec_ice = (
                    f"Aplica los offsets de punto cero detectados (Pt100 Sustancia: "
                    f"{ice_bath_hint.suggested_substance_offset_c:+.3f} °C, Pt100 Baño: "
                    f"{ice_bath_hint.suggested_bath_offset_c:+.3f} °C) para eliminar el desfase relativo "
                    f"de {ice_bath_hint.relative_diff_c:.3f} °C entre ambos sensores."
                )
                findings.append(
                    QualityFinding(
                        severity="info",
                        code="ICE_BATH_ZERO_DETECTED",
                        title="Meseta de calibración en baño de hielo (~0 °C) detectada",
                        detail=(
                            f"Entre t = {ice_bath_hint.start_time_s:.0f} s y {ice_bath_hint.end_time_s:.0f} s, "
                            f"Pt100 Sustancia lee {ice_bath_hint.substance_zero_c:+.3f} °C y Pt100 Baño lee "
                            f"{ice_bath_hint.bath_zero_c:+.3f} °C (diferencia relativa: {ice_bath_hint.relative_diff_c:.3f} °C)."
                        ),
                        recommendation=rec_ice,
                    )
                )
                recommendations.append(rec_ice)

        # 6. Cuantización discreta del ADC (escalones ~0.031–0.035 °C en enfriamiento lento)
        sub_diffs = np.abs(np.diff(signals.t_sub))
        nonzero_steps = sub_diffs[sub_diffs > 1e-6]
        if len(nonzero_steps) >= 30:
            min_step = float(np.percentile(nonzero_steps, 15))
            median_rate = float(np.median(np.abs(signals.dt_dt_min)))
            if min_step >= 0.025 and median_rate < 0.8 and params.smooth_window < 25:
                rec_quant = (
                    f"Se observa cuantización discreta del sensor (~{min_step:.3f} °C/paso) con cambio térmico lento; "
                    "subir la ventana Savitzky–Golay a 25–35 puntos suavizará aún más la derivada dT/dt."
                )
                findings.append(
                    QualityFinding(
                        severity="info",
                        code="ADC_QUANTIZATION_STEP",
                        title=f"Resolución discreta del Pt100 (~{min_step:.3f} °C por escalón)",
                        detail="Característico de módulos MAX31865 (15 bits) en enfriamientos lentos.",
                        recommendation=rec_quant,
                    )
                )
                recommendations.append(rec_quant)

        # 7. Si no se detectó plateau
        if not events.plateau.detected:
            score -= 25
            rec_no_plat = (
                "Verifica que el rango de temperaturas del archivo cruce el cambio de fase de la sustancia, "
                "o ajusta el 'Umbral |dT/dt| plateau' y la 'Duración mín. plateau' en los controles."
            )
            findings.append(
                QualityFinding(
                    severity="warning",
                    code="NO_PLATEAU_FOUND",
                    title="No se identificó un plateau de cambio de fase claro",
                    detail=(
                        "Con los umbrales actuales no hubo una meseta sostenida donde dT/dt ≈ 0 frente al baño María."
                    ),
                    recommendation=rec_no_plat,
                )
            )
            recommendations.append(rec_no_plat)

        score = int(np.clip(score, 0, 100))
        if score >= 90:
            grade = "excellent"
        elif score >= 72:
            grade = "good"
        elif score >= 48:
            grade = "warning"
        else:
            grade = "poor"

        if not findings:
            summary_text = (
                "Archivo limpio y bien formado: sin lecturas repetidas, sin valores corruptos ni huecos de adquisición."
            )
        else:
            summary_parts = []
            if dup_total > 0:
                summary_parts.append(f"{dup_total:,} lecturas repetidas eliminadas")
            if cleaned.time_gaps:
                summary_parts.append(f"{len(cleaned.time_gaps)} huecos temporales ({total_missing_s:.0f} s)")
            if thermal_shock.detected and thermal_shock.time_s is not None and thermal_shock.time_s <= float(signals.time_s[-1]):
                summary_parts.append(f"choque térmico en t={thermal_shock.time_s:.0f} s")
            if not summary_parts:
                summary_parts.append("observaciones menores de resolución o calibración")
            summary_text = "Datos limpiados y procesados (" + "; ".join(summary_parts) + ")."

        return DataQualityReport(
            grade=grade,
            score=score,
            summary_text=summary_text,
            raw_rows=raw_rows,
            exact_duplicate_rows_removed=cleaned.exact_duplicate_rows_removed,
            same_timestamp_rows_collapsed=cleaned.same_timestamp_rows_collapsed,
            invalid_rows_removed=cleaned.invalid_rows_removed,
            out_of_window_rows_removed=cleaned.out_of_window_rows_removed,
            time_gaps=cleaned.time_gaps,
            total_missing_seconds=total_missing_s,
            full_duration_s=cleaned.full_duration_s,
            thermal_shock=thermal_shock,
            ice_bath_hint=ice_bath_hint,
            findings=findings,
            recommendations=recommendations,
        )

    @staticmethod
    def _detect_thermal_shock(full_df: pl.DataFrame) -> ThermalShockHint:
        t = full_df.get_column("time_s").to_numpy().astype(np.float64)
        t_sub = full_df.get_column("temp_substance").to_numpy().astype(np.float64)
        t_bath = full_df.get_column("temp_bath").to_numpy().astype(np.float64)
        delta_t = full_df.get_column("delta_t").to_numpy().astype(np.float64)
        n = len(t)
        if n < 30:
            return ThermalShockHint(detected=False)

        dt = np.diff(t)
        dbath_per_min = np.divide(np.diff(t_bath), np.maximum(dt, 1.0)) * 60.0
        # Buscar un choque fuerte en el baño María en la segunda mitad del ensayo (ej. inmersión en baño de hielo)
        half = int(n * 0.45)
        shock_candidates = np.flatnonzero(
            (np.abs(dbath_per_min[half:]) >= 18.0) & (np.abs(delta_t[half + 1 :]) >= 6.0)
        )
        if len(shock_candidates) == 0:
            return ThermalShockHint(detected=False)

        first_idx = half + int(shock_candidates[0]) + 1
        # Buscar pico de ΔT alrededor del choque
        win_hi = min(n, first_idx + 120)
        peak_idx = first_idx + int(np.argmax(np.abs(delta_t[first_idx:win_hi])))
        # Retroceder hasta justo antes de que el baño comenzara a caer bruscamente
        pre_idx = first_idx
        while pre_idx > half and abs(float(dbath_per_min[pre_idx - 1])) > 3.0:
            pre_idx -= 1
        suggested_end = max(0.0, float(t[pre_idx]) - 30.0)

        # Confirmar que antes del choque hubo al menos algo de variación de temperatura (evitar falsos positivos)
        if suggested_end < 60.0 or float(np.ptp(t_sub[:pre_idx])) < 3.0:
            return ThermalShockHint(detected=False)

        return ThermalShockHint(
            detected=True,
            time_s=round(float(t[peak_idx]), 1),
            delta_t_jump_c=round(float(delta_t[peak_idx]), 3),
            suggested_end_time_s=round(suggested_end, 1),
        )

    @staticmethod
    def _detect_ice_bath_zero(full_df: pl.DataFrame) -> IceBathCalibrationHint:
        t = full_df.get_column("time_s").to_numpy().astype(np.float64)
        t_sub = full_df.get_column("temp_substance").to_numpy().astype(np.float64)
        t_bath = full_df.get_column("temp_bath").to_numpy().astype(np.float64)
        if len(t) < 40:
            return IceBathCalibrationHint(detected=False)

        # Región estable cerca de 0 °C (baño de hielo): ambos sensores dentro de [-1.5, +1.5] °C
        near_zero = (np.abs(t_sub) <= 1.5) & (np.abs(t_bath) <= 1.5)
        idx = np.flatnonzero(near_zero)
        if len(idx) < 20:
            return IceBathCalibrationHint(detected=False)

        # Tomar el tramo final más estable dentro de la zona de hielo (última mitad de idx)
        stable_idx = idx[len(idx) // 2 :]
        dur = float(t[idx[-1]] - t[idx[0]])
        if dur < 120.0:
            return IceBathCalibrationHint(detected=False)

        sub_std = float(np.std(t_sub[stable_idx]))
        bath_std = float(np.std(t_bath[stable_idx]))
        if sub_std > 0.15 or bath_std > 0.15:
            return IceBathCalibrationHint(detected=False)

        sub_zero = float(np.median(t_sub[stable_idx]))
        bath_zero = float(np.median(t_bath[stable_idx]))

        return IceBathCalibrationHint(
            detected=True,
            start_time_s=round(float(t[stable_idx[0]]), 1),
            end_time_s=round(float(t[stable_idx[-1]]), 1),
            substance_zero_c=round(sub_zero, 4),
            bath_zero_c=round(bath_zero, 4),
            suggested_substance_offset_c=round(-sub_zero, 4),
            suggested_bath_offset_c=round(-bath_zero, 4),
            relative_diff_c=round(abs(sub_zero - bath_zero), 4),
        )
