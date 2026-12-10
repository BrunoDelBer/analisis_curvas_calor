from __future__ import annotations

import numpy as np

from app.domain.interfaces import PlateauDetectionResult, ProcessedSignals
from app.schemas import AnalysisParams


class DifferentialPlateauDetector:
    """SRP: ubica el plateau combinando |dT_sust/dt| bajo y actividad térmica diferencial,
    permitiendo continuidad a través de huecos cortos si la temperatura permanece en la meseta.
    """

    @staticmethod
    def _find_contiguous_runs(
        mask: np.ndarray,
        time_s: np.ndarray,
        t_sub_smooth: np.ndarray,
        max_index_gap: int = 3,
        max_time_gap_s: float = 180.0,
        max_temp_jump_c: float = 0.55,
    ) -> list[tuple[int, int]]:
        n = len(mask)
        if n == 0:
            return []

        filled = mask.copy()
        idx = np.flatnonzero(filled)
        if len(idx) == 0:
            return []

        for i in range(len(idx) - 1):
            a, b = int(idx[i]), int(idx[i + 1])
            index_gap = b - a - 1
            time_gap = float(time_s[b] - time_s[a])
            temp_jump = abs(float(t_sub_smooth[b] - t_sub_smooth[a]))

            # Puentes de ruido pequeño (<= max_index_gap) o huecos de adquisición dentro de la misma meseta
            is_small_noise_gap = 0 < index_gap <= max_index_gap and time_gap <= 15.0
            is_plateau_bridged_gap = (
                index_gap <= max(max_index_gap, 12)
                and time_gap <= max_time_gap_s
                and temp_jump <= max_temp_jump_c
            )
            if is_small_noise_gap or is_plateau_bridged_gap:
                filled[a : b + 1] = True

        runs: list[tuple[int, int]] = []
        start: int | None = None
        for i, val in enumerate(filled):
            if val and start is None:
                start = i
            elif not val and start is not None:
                runs.append((start, i - 1))
                start = None
        if start is not None:
            runs.append((start, n - 1))
        return runs

    def detect(
        self,
        signals: ProcessedSignals,
        params: AnalysisParams,
    ) -> PlateauDetectionResult:
        ref_rate_min = float(np.percentile(np.abs(signals.dt_dt_min), 82))
        bath_rate_min = float(np.percentile(np.abs(signals.bath_dt_dt_min), 75))
        characteristic_rate = max(ref_rate_min, bath_rate_min, 0.5)

        if params.plateau_slope_threshold_c_per_min is not None:
            slope_thresh_min = float(params.plateau_slope_threshold_c_per_min)
        else:
            slope_thresh_min = float(np.clip(0.28 * characteristic_rate, 0.25, 2.2))

        max_gap_pts = max(2, int(round(4.0 / signals.dt_s)))
        best_run = self._pick_best_run(signals, slope_thresh_min, params.min_plateau_duration_s, max_gap_pts)

        if best_run is None and params.plateau_slope_threshold_c_per_min is None:
            relaxed_thresh = slope_thresh_min * 1.8
            best_run = self._pick_best_run(
                signals,
                relaxed_thresh,
                params.min_plateau_duration_s,
                max_gap_pts,
                penalize_edges=False,
            )
            if best_run is not None:
                slope_thresh_min = relaxed_thresh

        if best_run is None:
            return PlateauDetectionResult(
                detected=False,
                start_idx=None,
                end_idx=None,
                used_slope_threshold_c_per_min=round(slope_thresh_min, 4),
            )

        return PlateauDetectionResult(
            detected=True,
            start_idx=best_run[0],
            end_idx=best_run[1],
            used_slope_threshold_c_per_min=round(slope_thresh_min, 4),
        )

    def _pick_best_run(
        self,
        signals: ProcessedSignals,
        slope_thresh_min: float,
        min_duration_s: float,
        max_gap_pts: int,
        penalize_edges: bool = True,
    ) -> tuple[int, int] | None:
        n = len(signals.time_s)
        runs = self._find_contiguous_runs(
            np.abs(signals.dt_dt_min) <= slope_thresh_min,
            signals.time_s,
            signals.t_sub_smooth,
            max_index_gap=max_gap_pts,
        )
        abs_delta_t = np.abs(signals.t_sub_smooth - signals.t_bath_smooth)
        abs_delta_p50 = float(np.percentile(abs_delta_t, 50))

        best_run: tuple[int, int] | None = None
        best_score = -1.0

        for s_idx, e_idx in runs:
            dur = float(signals.time_s[e_idx] - signals.time_s[s_idx])
            if dur < min_duration_s:
                continue
            mean_dt_diff = float(np.mean(abs_delta_t[s_idx : e_idx + 1]))
            mean_bath_rate = float(np.mean(np.abs(signals.bath_dt_dt_min[s_idx : e_idx + 1])))

            # Evitar seleccionar una meseta isotérmica final de baño de hielo (~0 °C) cuando hay otra meseta activa
            mean_sub = float(np.mean(signals.t_sub_smooth[s_idx : e_idx + 1]))
            mean_bath = float(np.mean(signals.t_bath_smooth[s_idx : e_idx + 1]))
            is_final_ice_hold = (
                penalize_edges
                and e_idx >= int(n * 0.85)
                and abs(mean_sub) < 1.5
                and abs(mean_bath) < 1.5
                and mean_bath_rate < 0.08
            )
            edge_penalty = 0.08 if is_final_ice_hold else (
                0.35
                if penalize_edges
                and (s_idx <= 2 or e_idx >= n - 3)
                and mean_dt_diff < max(0.5, abs_delta_p50 * 0.6)
                else 1.0
            )
            thermal_activity = 1.0 + mean_dt_diff + 0.5 * mean_bath_rate
            score = dur * thermal_activity * edge_penalty
            if score > best_score:
                best_score = score
                best_run = (s_idx, e_idx)

        return best_run
