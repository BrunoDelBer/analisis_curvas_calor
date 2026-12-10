from __future__ import annotations

from app.schemas import CalibrationEvaluation, PlateauMetrics, ThermalPoint


class FixedPointCalibrationEvaluator:
    """SRP: calcula el error sistemático del Pt100 y el offset sugerido respecto a T_ref."""

    def evaluate(
        self,
        reference_temp_c: float | None,
        liquidus: ThermalPoint | None,
        plateau: PlateauMetrics,
    ) -> CalibrationEvaluation | None:
        if reference_temp_c is None:
            return None

        ref_t = float(reference_temp_c)
        liq_t = liquidus.temperature_c if liquidus else None
        plat_med = plateau.median_temp_c if plateau.detected else None
        liq_err = round(liq_t - ref_t, 4) if liq_t is not None else None
        plat_err = round(plat_med - ref_t, 4) if plat_med is not None else None

        primary_err = liq_err if liq_err is not None else plat_err
        suggested_offset = round(-primary_err, 4) if primary_err is not None else None

        return CalibrationEvaluation(
            reference_temp_c=round(ref_t, 4),
            measured_liquidus_c=liq_t,
            liquidus_error_c=liq_err,
            measured_plateau_median_c=plat_med,
            plateau_error_c=plat_err,
            suggested_offset_c=suggested_offset,
        )
