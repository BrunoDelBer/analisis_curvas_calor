from __future__ import annotations

from typing import Literal

import numpy as np
from scipy.integrate import cumulative_trapezoid

from app.domain.interfaces import LatentHeatResult, PhaseEventsResult, ProcessedSignals
from app.schemas import LatentHeatMetrics


class NewtonianLatentHeatEstimator:
    """SRP: estima la línea base newtoniana usando T_baño, área de calor latente y fracción de fase."""

    def estimate(
        self,
        signals: ProcessedSignals,
        events: PhaseEventsResult,
        mode: Literal["cooling", "heating"],
    ) -> LatentHeatResult:
        n = len(signals.time_s)
        base_mask = np.ones(n, dtype=bool)
        if events.plateau.detected:
            pad = max(5, int(round(15.0 / signals.dt_s)))
            base_mask[max(0, events.trans_start_idx - pad) : min(n, events.trans_end_idx + pad + 1)] = False

        driving_temp = signals.t_bath_smooth - signals.t_sub_smooth
        newtonian_k: float | None = None
        if np.sum(base_mask) >= 10 and np.std(driving_temp[base_mask]) > 0.15:
            x_base = driving_temp[base_mask]
            y_base = signals.dt_dt_s[base_mask]
            design = np.column_stack([x_base, np.ones_like(x_base)])
            coef, *_ = np.linalg.lstsq(design, y_base, rcond=None)
            k_est = float(max(0.0, coef[0]))
            c0_est = float(coef[1])
            newtonian_k = round(k_est, 6)
            baseline_dt_dt_s = k_est * driving_temp + c0_est
        else:
            baseline_dt_dt_s = np.zeros(n, dtype=np.float64)

        phase_fraction = np.zeros(n, dtype=np.float64)
        latent_area_c: float | None = None

        if events.plateau.detected and events.trans_end_idx > events.trans_start_idx + 2:
            t_seg = signals.time_s[events.trans_start_idx : events.trans_end_idx + 1]
            dt_seg = signals.dt_dt_s[events.trans_start_idx : events.trans_end_idx + 1]
            base_seg = baseline_dt_dt_s[events.trans_start_idx : events.trans_end_idx + 1]
            excess = np.maximum(0.0, dt_seg - base_seg) if mode == "cooling" else np.maximum(0.0, base_seg - dt_seg)

            cum_area = cumulative_trapezoid(excess, t_seg, initial=0.0)
            total_area = float(cum_area[-1])
            if total_area > 1e-4:
                latent_area_c = round(total_area, 4)
                phase_fraction[events.trans_start_idx : events.trans_end_idx + 1] = np.clip(
                    cum_area / total_area,
                    0.0,
                    1.0,
                )
                phase_fraction[events.trans_end_idx + 1 :] = 1.0
            else:
                p_indices = np.flatnonzero(events.in_plateau)
                if len(p_indices) >= 2:
                    ps, pe = int(p_indices[0]), int(p_indices[-1])
                    phase_fraction[ps : pe + 1] = np.linspace(0.0, 1.0, pe - ps + 1)
                    phase_fraction[pe + 1 :] = 1.0

        peak_dt_idx = int(np.argmax(signals.delta_t)) if mode == "cooling" else int(np.argmin(signals.delta_t))
        mean_delta_t_plateau = (
            round(float(np.mean(signals.delta_t[events.in_plateau])), 4)
            if np.any(events.in_plateau)
            else None
        )

        metrics = LatentHeatMetrics(
            newtonian_k_per_s=newtonian_k,
            latent_area_c=latent_area_c,
            peak_delta_t_c=round(float(signals.delta_t[peak_dt_idx]), 4),
            peak_delta_t_time_s=round(float(signals.time_s[peak_dt_idx]), 3),
            mean_delta_t_in_plateau_c=mean_delta_t_plateau,
        )

        return LatentHeatResult(
            metrics=metrics,
            baseline_dt_dt_min=baseline_dt_dt_s * 60.0,
            phase_fraction=phase_fraction,
        )
