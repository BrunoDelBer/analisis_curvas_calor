from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

import numpy as np

from app.domain.interfaces import (
    PhaseEventsResult,
    PlateauDetectionResult,
    ProcessedSignals,
)
from app.schemas import PlateauMetrics, SupercoolingMetrics, ThermalPoint


class BasePhaseEventStrategy(ABC):
    """LSP / OCP: clase base abstracta que garantiza invariantes comunes de salida."""

    mode: Literal["cooling", "heating"]

    def extract_events(
        self,
        signals: ProcessedSignals,
        plateau_bounds: PlateauDetectionResult,
    ) -> PhaseEventsResult:
        n = len(signals.time_s)
        if not plateau_bounds.detected or plateau_bounds.start_idx is None or plateau_bounds.end_idx is None:
            return PhaseEventsResult(
                plateau=PlateauMetrics(detected=False),
                liquidus=None,
                solidus=None,
                supercooling=SupercoolingMetrics(detected=False),
                in_plateau=np.zeros(n, dtype=bool),
                trans_start_idx=0,
                trans_end_idx=n - 1,
                key_indices={0, n - 1},
            )
        return self._extract_with_plateau(signals, plateau_bounds.start_idx, plateau_bounds.end_idx)

    @abstractmethod
    def _extract_with_plateau(
        self,
        signals: ProcessedSignals,
        p_start: int,
        p_end: int,
    ) -> PhaseEventsResult:
        """Implementación específica por régimen térmico."""

    @staticmethod
    def _make_point(
        idx: int,
        time_s: np.ndarray,
        t_sub: np.ndarray,
        t_bath: np.ndarray,
        method: str,
        description: str,
    ) -> ThermalPoint:
        clamped = int(np.clip(idx, 0, len(time_s) - 1))
        ts = float(t_sub[clamped])
        tb = float(t_bath[clamped])
        return ThermalPoint(
            time_s=round(float(time_s[clamped]), 3),
            temperature_c=round(ts, 4),
            bath_temp_c=round(tb, 4),
            delta_t_c=round(ts - tb, 4),
            method=method,
            description=description,
        )

    @staticmethod
    def _tangent_intersection_time(
        t1: np.ndarray,
        y1: np.ndarray,
        t2: np.ndarray,
        y2: np.ndarray,
    ) -> float | None:
        if len(t1) < 3 or len(t2) < 3:
            return None
        m1, b1 = np.polyfit(t1, y1, 1)
        m2, b2 = np.polyfit(t2, y2, 1)
        denom = m1 - m2
        if abs(denom) < 1e-8:
            return None
        return float((b2 - b1) / denom)

    @staticmethod
    def _build_plateau_metrics(
        signals: ProcessedSignals,
        p_start: int,
        p_end: int,
    ) -> tuple[PlateauMetrics, np.ndarray]:
        n = len(signals.time_s)
        in_plateau = np.zeros(n, dtype=bool)
        in_plateau[p_start : p_end + 1] = True
        plat_t = signals.time_s[p_start : p_end + 1]
        plat_y = signals.t_sub[p_start : p_end + 1]
        slope_s = float(np.polyfit(plat_t, plat_y, 1)[0]) if len(plat_t) >= 2 else 0.0

        metrics = PlateauMetrics(
            detected=True,
            start_time_s=round(float(plat_t[0]), 3),
            end_time_s=round(float(plat_t[-1]), 3),
            duration_s=round(float(plat_t[-1] - plat_t[0]), 3),
            mean_temp_c=round(float(np.mean(plat_y)), 4),
            median_temp_c=round(float(np.median(plat_y)), 4),
            max_temp_c=round(float(np.max(plat_y)), 4),
            min_temp_c=round(float(np.min(plat_y)), 4),
            std_temp_c=round(float(np.std(plat_y)), 4),
            slope_c_per_min=round(slope_s * 60.0, 4),
            point_count=int(len(plat_t)),
        )
        return metrics, in_plateau


class CoolingPhaseStrategy(BasePhaseEventStrategy):
    """SRP / OCP / LSP: extrae sobreenfriamiento, recalescencia, liquidus y solidus en enfriamiento."""

    mode: Literal["cooling", "heating"] = "cooling"

    def _extract_with_plateau(
        self,
        signals: ProcessedSignals,
        p_start: int,
        p_end: int,
    ) -> PhaseEventsResult:
        n = len(signals.time_s)
        p_len = max(1, p_end - p_start + 1)
        key_indices: set[int] = {0, n - 1}
        supercooling = SupercoolingMetrics(detected=False)

        # 1. Sobreenfriamiento y recalescencia antes/al inicio del plateau
        search_lo = max(0, p_start - max(int(p_len * 0.7), int(round(60.0 / signals.dt_s))))
        search_hi = min(n - 1, p_start + max(5, int(p_len * 0.25)))
        min_idx = search_lo + int(np.argmin(signals.t_sub_smooth[search_lo : search_hi + 1]))

        rec_hi = min(n - 1, max(p_start + int(p_len * 0.45), min_idx + max(5, int(round(20.0 / signals.dt_s)))))
        rec_idx_detected: int | None = None
        if min_idx < rec_hi:
            rec_idx = min_idx + int(np.argmax(signals.t_sub_smooth[min_idx : rec_hi + 1]))
            rebound = float(signals.t_sub_smooth[rec_idx] - signals.t_sub_smooth[min_idx])
            if rebound >= 0.08 and min_idx < rec_idx:
                min_point = self._make_point(
                    min_idx,
                    signals.time_s,
                    signals.t_sub,
                    signals.t_bath,
                    method="local_min_before_recalescence",
                    description="Mínimo de sobreenfriamiento: inicio de nucleación (formación del primer cristal estable).",
                )
                rec_point = self._make_point(
                    rec_idx,
                    signals.time_s,
                    signals.t_sub,
                    signals.t_bath,
                    method="recalescence_peak",
                    description="Pico de recalescencia tras liberar calor latente inicial; establece la temperatura del plateau.",
                )
                supercooling = SupercoolingMetrics(
                    detected=True,
                    min_point=min_point,
                    recalescence_peak=rec_point,
                    undercooling_delta_c=round(float(signals.t_sub[rec_idx] - signals.t_sub[min_idx]), 4),
                )
                p_start = max(p_start, rec_idx)
                rec_idx_detected = rec_idx
                key_indices.update({min_idx, rec_idx})

        # 2. Liquidus en enfriamiento (inicio de equilibrio tras recalescencia)
        if rec_idx_detected is not None:
            liq_idx = rec_idx_detected
        else:
            first_third_end = min(p_end, p_start + max(3, int(p_len * 0.35)))
            liq_idx = p_start + int(np.argmax(signals.t_sub_smooth[p_start : first_third_end + 1]))

        liquidus = self._make_point(
            liq_idx,
            signals.time_s,
            signals.t_sub_smooth,
            signals.t_bath_smooth,
            method="cooling_plateau_max_equilibrium",
            description="Liquidus (T_L) en enfriamiento: temperatura de equilibrio donde comienza la solidificación primaria.",
        )

        # 3. Solidus / fin de solidificación (codo descendente de salida del plateau)
        exit_lo = max(p_start + max(3, int((p_end - p_start) * 0.55)), p_start)
        exit_hi = min(n - 1, p_end + max(5, int(p_len * 0.25)))
        sol_idx = p_end
        if exit_hi > exit_lo + 2:
            sol_idx = exit_lo + int(np.argmin(signals.d2t_dt2[exit_lo : exit_hi + 1]))
            post_start = min(n - 4, p_end + max(3, int(round(8.0 / signals.dt_s))))
            post_end = min(n, post_start + max(8, int(round(30.0 / signals.dt_s))))
            plat_lo = p_start + int((p_end - p_start) * 0.25)
            plat_hi = p_start + int((p_end - p_start) * 0.80)
            if plat_hi - plat_lo >= 4 and post_end - post_start >= 4:
                t_inter = self._tangent_intersection_time(
                    signals.time_s[plat_lo:plat_hi],
                    signals.t_sub_smooth[plat_lo:plat_hi],
                    signals.time_s[post_start:post_end],
                    signals.t_sub_smooth[post_start:post_end],
                )
                if t_inter is not None and signals.time_s[exit_lo] <= t_inter <= signals.time_s[exit_hi]:
                    sol_idx = int(np.argmin(np.abs(signals.time_s - t_inter)))

        p_end = max(p_start + 2, sol_idx)
        solidus = self._make_point(
            sol_idx,
            signals.time_s,
            signals.t_sub_smooth,
            signals.t_bath_smooth,
            method="cooling_exit_knee_tangent",
            description="Solidus (T_S) / fin del plateau: solidificación completa (se agota el calor latente).",
        )

        plateau, in_plateau = self._build_plateau_metrics(signals, p_start, p_end)
        trans_start_idx = min_idx if supercooling.detected else p_start
        trans_end_idx = min(n - 1, p_end + max(3, int(round(10.0 / signals.dt_s))))
        key_indices.update({p_start, p_end, liq_idx, sol_idx})

        return PhaseEventsResult(
            plateau=plateau,
            liquidus=liquidus,
            solidus=solidus,
            supercooling=supercooling,
            in_plateau=in_plateau,
            trans_start_idx=trans_start_idx,
            trans_end_idx=trans_end_idx,
            key_indices=key_indices,
        )


class HeatingPhaseStrategy(BasePhaseEventStrategy):
    """SRP / OCP / LSP: extrae solidus (inicio de fusión) y liquidus (desaparece último cristal)."""

    mode: Literal["cooling", "heating"] = "heating"

    def _extract_with_plateau(
        self,
        signals: ProcessedSignals,
        p_start: int,
        p_end: int,
    ) -> PhaseEventsResult:
        n = len(signals.time_s)
        p_len = max(1, p_end - p_start + 1)
        key_indices: set[int] = {0, n - 1}

        # 1. Solidus (inicio de fusión)
        entry_lo = max(0, p_start - max(5, int(p_len * 0.25)))
        entry_hi = min(p_end, p_start + max(4, int(p_len * 0.30)))
        sol_idx = p_start
        if entry_hi > entry_lo + 2:
            sol_idx = entry_lo + int(np.argmin(signals.d2t_dt2[entry_lo : entry_hi + 1]))
            pre_end = max(4, p_start - max(3, int(round(8.0 / signals.dt_s))))
            pre_start = max(0, pre_end - max(8, int(round(30.0 / signals.dt_s))))
            plat_lo = p_start + int(p_len * 0.15)
            plat_hi = p_start + int(p_len * 0.70)
            if pre_end - pre_start >= 4 and plat_hi - plat_lo >= 4:
                t_inter = self._tangent_intersection_time(
                    signals.time_s[pre_start:pre_end],
                    signals.t_sub_smooth[pre_start:pre_end],
                    signals.time_s[plat_lo:plat_hi],
                    signals.t_sub_smooth[plat_lo:plat_hi],
                )
                if t_inter is not None and signals.time_s[entry_lo] <= t_inter <= signals.time_s[entry_hi]:
                    sol_idx = int(np.argmin(np.abs(signals.time_s - t_inter)))

        solidus = self._make_point(
            sol_idx,
            signals.time_s,
            signals.t_sub_smooth,
            signals.t_bath_smooth,
            method="heating_onset_tangent",
            description="Solidus (T_S) en calentamiento: inicio de la fusión (aparece la primera fracción líquida).",
        )

        # 2. Liquidus (fin de fusión — el último cristal sólido desaparece)
        exit_lo = max(sol_idx + 2, p_start + int(p_len * 0.55))
        exit_hi = min(n - 1, p_end + max(6, int(p_len * 0.30)))
        liq_idx = p_end
        if exit_hi > exit_lo + 2:
            liq_idx = exit_lo + int(np.argmax(signals.d2t_dt2[exit_lo : exit_hi + 1]))
            post_start = min(n - 4, p_end + max(3, int(round(10.0 / signals.dt_s))))
            post_end = min(n, post_start + max(8, int(round(35.0 / signals.dt_s))))
            plat_lo = p_start + int(p_len * 0.20)
            plat_hi = p_start + int(p_len * 0.80)
            if plat_hi - plat_lo >= 4 and post_end - post_start >= 4:
                t_inter = self._tangent_intersection_time(
                    signals.time_s[plat_lo:plat_hi],
                    signals.t_sub_smooth[plat_lo:plat_hi],
                    signals.time_s[post_start:post_end],
                    signals.t_sub_smooth[post_start:post_end],
                )
                if t_inter is not None and signals.time_s[exit_lo] <= t_inter <= signals.time_s[exit_hi]:
                    liq_idx = int(np.argmin(np.abs(signals.time_s - t_inter)))

        p_start = sol_idx
        p_end = max(p_start + 2, liq_idx)
        liquidus = self._make_point(
            liq_idx,
            signals.time_s,
            signals.t_sub_smooth,
            signals.t_bath_smooth,
            method="heating_liquidus_exit_tangent",
            description="Liquidus (T_L): desaparición del último cristal sólido (muestra 100 % líquida).",
        )

        plateau, in_plateau = self._build_plateau_metrics(signals, p_start, p_end)
        trans_start_idx = max(0, p_start - max(3, int(round(8.0 / signals.dt_s))))
        trans_end_idx = min(n - 1, p_end + max(3, int(round(10.0 / signals.dt_s))))
        key_indices.update({p_start, p_end, sol_idx, liq_idx})

        return PhaseEventsResult(
            plateau=plateau,
            liquidus=liquidus,
            solidus=solidus,
            supercooling=SupercoolingMetrics(detected=False),
            in_plateau=in_plateau,
            trans_start_idx=trans_start_idx,
            trans_end_idx=trans_end_idx,
            key_indices=key_indices,
        )
