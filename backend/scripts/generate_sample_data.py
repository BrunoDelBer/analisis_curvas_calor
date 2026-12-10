"""Genera archivos Excel (.xlsx) realistas simulando una ESP32 con 2x RTD Pt100
(uno en la sustancia y otro en el baño María) para enfriamiento/solidificación
y calentamiento/fusión.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import openpyxl

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def simulate_cooling_curve(seed: int = 42) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Simula enfriamiento en baño María con sobreenfriamiento, recalescencia y plateau."""
    rng = np.random.default_rng(seed)
    n = 720  # 12 minutos a 1 Hz
    dt = 1.0
    t = np.arange(n, dtype=float) * dt

    # Baño María enfriándose suavemente de 72 °C hacia 24 °C
    t_bath = 24.0 + 48.0 * np.exp(-t / 340.0)

    t_sub = np.zeros(n, dtype=float)
    t_sub[0] = 73.2
    t_liquidus = 54.05
    t_nucleation = 52.35
    k_heat = 0.0115  # constante de transferencia U*A/(m*c_p) [1/s]
    latent_temp_equiv = 34.0  # ΔH_f / c_p equivalente en °C

    state = "liquid"
    f_solid = 0.0
    recal_steps = 0

    for i in range(1, n):
        q_loss = k_heat * (t_bath[i - 1] - t_sub[i - 1])  # negativo al enfriar

        if state == "liquid":
            t_next = t_sub[i - 1] + q_loss * dt
            if t_next <= t_nucleation:
                state = "recalescence"
                recal_steps = 0
            t_sub[i] = t_next

        elif state == "recalescence":
            # Liberación súbita de calor latente al formarse los primeros cristales
            recal_steps += 1
            target = t_liquidus - 0.04 * f_solid
            t_next = t_sub[i - 1] + 0.24 * (target - t_sub[i - 1])
            f_solid = min(1.0, f_solid + 0.008)
            t_sub[i] = t_next
            if recal_steps >= 16 or t_next >= target - 0.03:
                state = "plateau"

        elif state == "plateau":
            # El calor latente sostiene la temperatura casi constante (leve descenso por trazas de impurezas)
            t_eq = t_liquidus - 0.55 * (f_solid**1.6)
            df_s = max(0.0, (-q_loss * dt) / latent_temp_equiv)
            f_solid = min(1.0, f_solid + df_s)
            t_sub[i] = t_sub[i - 1] + 0.30 * (t_eq - t_sub[i - 1])
            if f_solid >= 1.0:
                state = "solid"

        else:
            # Sólido completamente formado: pierde solo calor sensible
            t_sub[i] = t_sub[i - 1] + (k_heat * 1.12) * (t_bath[i - 1] - t_sub[i - 1]) * dt

    # Ruido realista de RTD Pt100 + MAX31865 (~0.025 °C)
    t_sub_noisy = t_sub + rng.normal(0.0, 0.025, size=n)
    t_bath_noisy = t_bath + rng.normal(0.0, 0.022, size=n)
    return t, t_sub_noisy, t_bath_noisy


def simulate_heating_curve(seed: int = 108) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Simula calentamiento/fusión en baño María con solidus, plateau y liquidus."""
    rng = np.random.default_rng(seed)
    n = 720  # 12 minutos a 1 Hz
    dt = 1.0
    t = np.arange(n, dtype=float) * dt

    # Baño María calentando suavemente de 28 °C hacia 78 °C
    t_bath = 78.0 - 50.0 * np.exp(-t / 290.0)

    t_sub = np.zeros(n, dtype=float)
    t_sub[0] = 27.4
    t_solidus = 52.85
    t_liquidus = 54.25
    k_heat = 0.0125
    latent_temp_equiv = 31.0

    state = "solid"
    f_liquid = 0.0

    for i in range(1, n):
        q_in = k_heat * (t_bath[i - 1] - t_sub[i - 1])  # positivo al calentar

        if state == "solid":
            t_next = t_sub[i - 1] + q_in * dt
            if t_next >= t_solidus:
                state = "melting"
                t_next = t_solidus
            t_sub[i] = t_next

        elif state == "melting":
            # Fusión progresiva desde solidus hasta liquidus (último cristal desaparece en f_liquid = 1)
            df_l = max(0.0, (q_in * dt) / latent_temp_equiv)
            f_liquid = min(1.0, f_liquid + df_l)
            # Curva de fusión con ligera curvatura tipo van 't Hoff hacia el liquidus
            t_eq = t_solidus + (t_liquidus - t_solidus) * (f_liquid**0.75)
            t_sub[i] = t_sub[i - 1] + 0.35 * (t_eq - t_sub[i - 1])
            if f_liquid >= 1.0:
                state = "liquid"

        else:
            # 100 % líquido: acelera rápidamente hacia la temperatura del baño María
            t_sub[i] = t_sub[i - 1] + (k_heat * 1.15) * (t_bath[i - 1] - t_sub[i - 1]) * dt

    t_sub_noisy = t_sub + rng.normal(0.0, 0.025, size=n)
    t_bath_noisy = t_bath + rng.normal(0.0, 0.022, size=n)
    return t, t_sub_noisy, t_bath_noisy


def write_esp32_excel(path: Path, t: np.ndarray, t_sub: np.ndarray, t_bath: np.ndarray, sheet_title: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title
    ws.append(["timestamp", "tiempo_s", "pt100_sustancia_c", "pt100_bano_maria_c"])

    start_dt = datetime(2026, 12, 8, 10, 0, 0)
    for sec, ts, tb in zip(t, t_sub, t_bath):
        ts_dt = start_dt + timedelta(seconds=float(sec))
        ws.append([ts_dt.strftime("%Y-%m-%d %H:%M:%S"), round(float(sec), 2), round(float(ts), 4), round(float(tb), 4)])

    wb.save(path)


def main() -> None:
    t_c, sub_c, bath_c = simulate_cooling_curve()
    write_esp32_excel(
        SAMPLE_DIR / "enfriamiento_esp32_pt100.xlsx",
        t_c,
        sub_c,
        bath_c,
        sheet_title="Enfriamiento_ESP32",
    )

    t_h, sub_h, bath_h = simulate_heating_curve()
    write_esp32_excel(
        SAMPLE_DIR / "calentamiento_fusion_esp32_pt100.xlsx",
        t_h,
        sub_h,
        bath_h,
        sheet_title="Fusion_ESP32",
    )
    print(f"Archivos de ejemplo generados en: {SAMPLE_DIR}")


if __name__ == "__main__":
    main()
