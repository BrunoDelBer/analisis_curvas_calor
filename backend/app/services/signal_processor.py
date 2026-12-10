from __future__ import annotations

from typing import Literal

import numpy as np
import polars as pl
from scipy.signal import savgol_filter

from app.domain.interfaces import ProcessedSignals


class SavitzkyGolaySignalProcessor:
    """SRP / LSP: suaviza series de ambos Pt100 y calcula derivadas segmentando por huecos temporales."""

    @staticmethod
    def _clamp_odd_window(requested: int, n: int) -> int:
        max_odd = n if n % 2 == 1 else n - 1
        win = min(requested, max_odd)
        if win % 2 == 0:
            win -= 1
        return max(5, win)

    def process(
        self,
        df: pl.DataFrame,
        smooth_window: int,
        gap_threshold_s: float = 10.0,
    ) -> ProcessedSignals:
        time_s = df.get_column("time_s").to_numpy().astype(np.float64)
        t_sub = df.get_column("temp_substance").to_numpy().astype(np.float64)
        t_bath = df.get_column("temp_bath").to_numpy().astype(np.float64)
        delta_t = df.get_column("delta_t").to_numpy().astype(np.float64)
        n = len(time_s)

        diffs = np.diff(time_s)
        valid_small_diffs = diffs[(diffs > 0) & (diffs <= gap_threshold_s)]
        if len(valid_small_diffs) > 0:
            dt_s = float(np.median(valid_small_diffs))
        else:
            pos_diffs = diffs[diffs > 0]
            dt_s = float(np.median(pos_diffs)) if len(pos_diffs) > 0 else 1.0
        dt_s = max(dt_s, 1e-4)

        # Identificar índices donde comienza un nuevo tramo tras un hueco temporal > gap_threshold_s
        gap_starts = [int(i + 1) for i in np.flatnonzero(diffs > gap_threshold_s)]
        boundaries = [0, *gap_starts, n]

        t_sub_smooth = np.empty(n, dtype=np.float64)
        t_bath_smooth = np.empty(n, dtype=np.float64)
        dt_dt_s = np.zeros(n, dtype=np.float64)
        d2t_dt2 = np.zeros(n, dtype=np.float64)
        bath_dt_dt_s = np.zeros(n, dtype=np.float64)

        used_win_global = self._clamp_odd_window(smooth_window, n)

        for seg_idx in range(len(boundaries) - 1):
            lo, hi = boundaries[seg_idx], boundaries[seg_idx + 1]
            seg_len = hi - lo
            seg_t = time_s[lo:hi]
            seg_sub = t_sub[lo:hi]
            seg_bath = t_bath[lo:hi]

            if seg_len >= 5:
                seg_win = self._clamp_odd_window(smooth_window, seg_len)
                seg_diffs = np.diff(seg_t)
                seg_pos = seg_diffs[seg_diffs > 0]
                seg_dt = max(float(np.median(seg_pos)) if len(seg_pos) > 0 else dt_s, 1e-4)

                poly_smooth = 2 if seg_win >= 5 else 1
                poly_d2 = 3 if seg_win >= 7 else 2

                t_sub_smooth[lo:hi] = savgol_filter(seg_sub, window_length=seg_win, polyorder=poly_smooth)
                t_bath_smooth[lo:hi] = savgol_filter(seg_bath, window_length=seg_win, polyorder=poly_smooth)
                dt_dt_s[lo:hi] = savgol_filter(seg_sub, window_length=seg_win, polyorder=poly_smooth, deriv=1, delta=seg_dt)
                d2t_dt2[lo:hi] = savgol_filter(seg_sub, window_length=seg_win, polyorder=poly_d2, deriv=2, delta=seg_dt)
                bath_dt_dt_s[lo:hi] = savgol_filter(seg_bath, window_length=seg_win, polyorder=poly_smooth, deriv=1, delta=seg_dt)
            elif seg_len >= 2:
                t_sub_smooth[lo:hi] = seg_sub
                t_bath_smooth[lo:hi] = seg_bath
                dt_dt_s[lo:hi] = np.gradient(seg_sub, seg_t)
                bath_dt_dt_s[lo:hi] = np.gradient(seg_bath, seg_t)
                if seg_len >= 3:
                    d2t_dt2[lo:hi] = np.gradient(dt_dt_s[lo:hi], seg_t)
            else:
                t_sub_smooth[lo:hi] = seg_sub
                t_bath_smooth[lo:hi] = seg_bath

        return ProcessedSignals(
            time_s=time_s,
            t_sub=t_sub,
            t_bath=t_bath,
            delta_t=delta_t,
            t_sub_smooth=t_sub_smooth,
            t_bath_smooth=t_bath_smooth,
            dt_dt_s=dt_dt_s,
            dt_dt_min=dt_dt_s * 60.0,
            d2t_dt2=d2t_dt2,
            bath_dt_dt_min=bath_dt_dt_s * 60.0,
            dt_s=dt_s,
            used_smooth_window=used_win_global,
            gap_indices=gap_starts,
        )


class TrendRegimeClassifier:
    """SRP: determina si el experimento corresponde a enfriamiento o calentamiento."""

    def classify(
        self,
        signals: ProcessedSignals,
        requested_mode: Literal["auto", "cooling", "heating"],
    ) -> Literal["cooling", "heating"]:
        if requested_mode != "auto":
            return requested_mode
        edge = max(5, int(len(signals.t_sub_smooth) * 0.08))
        sub_delta = float(np.mean(signals.t_sub_smooth[-edge:]) - np.mean(signals.t_sub_smooth[:edge]))
        bath_delta = float(np.mean(signals.t_bath_smooth[-edge:]) - np.mean(signals.t_bath_smooth[:edge]))
        return "cooling" if (sub_delta + 0.5 * bath_delta) < 0 else "heating"
