from __future__ import annotations

import polars as pl
import pytest
from fastapi.testclient import TestClient

from app.dependencies import SAMPLE_DIR, get_analysis_service, get_inspection_service
from app.domain.interfaces import ExcelSource
from app.main import app
from app.schemas import AnalysisParams
from app.services.calibration_evaluator import FixedPointCalibrationEvaluator
from app.services.column_mapper import HeuristicColumnMapper
from app.services.data_quality_analyzer import ThermalDataQualityAnalyzer
from app.services.latent_heat_estimator import NewtonianLatentHeatEstimator
from app.services.phase_strategies import CoolingPhaseStrategy, HeatingPhaseStrategy
from app.services.plateau_detector import DifferentialPlateauDetector
from app.services.signal_processor import SavitzkyGolaySignalProcessor, TrendRegimeClassifier
from app.services.thermal_cleaner import Pt100PolarsCleaner
from app.services.thermal_pipeline import ThermalAnalysisService
from scripts.generate_sample_data import main as generate_samples

client = TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def ensure_sample_files() -> None:
    cooling = SAMPLE_DIR / "enfriamiento_esp32_pt100.xlsx"
    heating = SAMPLE_DIR / "calentamiento_fusion_esp32_pt100.xlsx"
    if not cooling.exists() or not heating.exists():
        generate_samples()


def test_health_endpoint() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "python_version" in body
    assert "polars_version" in body


def test_list_samples_includes_real_xlsm_and_simulated_xlsx() -> None:
    resp = client.get("/api/samples")
    assert resp.status_code == 200
    samples = resp.json()
    ids = {s["id"] for s in samples}
    assert "enfriamiento_pt100" in ids
    assert "calentamiento_fusion_pt100" in ids
    if (SAMPLE_DIR / "ejemplo_29Sep2026.xlsm").exists():
        assert "laurico_puro_esp32" in ids


def test_inspect_excel_column_detection() -> None:
    path = SAMPLE_DIR / "enfriamiento_esp32_pt100.xlsx"
    info = get_inspection_service().inspect(path, filename=path.name)
    assert info.file_format == "xlsx"
    assert info.row_count == 720
    assert info.suggested_mapping.substance_col == "pt100_sustancia_c"
    assert info.suggested_mapping.bath_col == "pt100_bano_maria_c"
    assert info.suggested_mapping.time_col in ("tiempo_s", "timestamp")


def test_cooling_analysis_detects_plateau_supercooling_liquidus_and_solidus() -> None:
    path = SAMPLE_DIR / "enfriamiento_esp32_pt100.xlsx"
    params = AnalysisParams(time_col="tiempo_s", reference_temp_c=54.0)
    res, enriched = get_analysis_service().analyze(path, filename=path.name, params=params)

    assert res.summary.mode == "cooling"
    assert res.plateau.detected is True
    assert res.plateau.duration_s is not None and res.plateau.duration_s >= 100.0
    assert res.plateau.mean_temp_c is not None and abs(res.plateau.mean_temp_c - 53.9) < 0.6

    assert res.supercooling.detected is True
    assert res.supercooling.min_point is not None
    assert abs(res.supercooling.min_point.temperature_c - 52.35) < 0.35
    assert res.supercooling.undercooling_delta_c is not None and res.supercooling.undercooling_delta_c > 1.0

    assert res.liquidus is not None
    assert abs(res.liquidus.temperature_c - 54.05) < 0.35
    assert res.solidus is not None
    assert res.solidus.time_s > res.liquidus.time_s

    assert res.latent_heat.peak_delta_t_c is not None and res.latent_heat.peak_delta_t_c > 5.0
    assert res.calibration is not None
    assert res.calibration.liquidus_error_c is not None and abs(res.calibration.liquidus_error_c) < 0.4
    assert res.data_quality.grade == "excellent"
    assert res.data_quality.score == 100
    assert res.data_quality.exact_duplicate_rows_removed == 0
    assert len(res.data_quality.time_gaps) == 0
    assert enriched.height == 720


def test_heating_analysis_detects_solidus_plateau_and_liquidus() -> None:
    path = SAMPLE_DIR / "calentamiento_fusion_esp32_pt100.xlsx"
    params = AnalysisParams(time_col="tiempo_s", reference_temp_c=54.25)
    res, _ = get_analysis_service().analyze(path, filename=path.name, params=params)

    assert res.summary.mode == "heating"
    assert res.plateau.detected is True
    assert res.plateau.duration_s is not None and res.plateau.duration_s >= 100.0
    assert res.solidus is not None
    assert res.liquidus is not None
    assert res.liquidus.time_s > res.solidus.time_s
    assert abs(res.solidus.temperature_c - 52.85) < 0.5
    assert abs(res.liquidus.temperature_c - 54.25) < 0.5
    assert res.latent_heat.peak_delta_t_c is not None and res.latent_heat.peak_delta_t_c < -5.0
    assert res.data_quality.grade == "excellent"


def test_real_arduino_xlsm_dedup_gaps_shock_ice_bath_and_trimmed_lauric_plateau() -> None:
    xlsm_path = SAMPLE_DIR / "ejemplo_29Sep2026.xlsm"
    if not xlsm_path.exists():
        pytest.skip("Archivo real ejemplo_29Sep2026.xlsm no disponible en sample_data.")

    # 1. Inspección debe detectar formato xlsm y Numero_Lectura + timestamp
    info = get_inspection_service().inspect(xlsm_path, filename=xlsm_path.name)
    assert info.file_format == "xlsm"
    assert info.suggested_mapping.time_col == "timestamp"
    assert info.suggested_mapping.reading_col == "Numero_Lectura"
    assert info.suggested_mapping.substance_col == "pt100_sustancia_c"
    assert info.suggested_mapping.bath_col == "pt100_bano_maria_c"

    # 2. Análisis sobre archivo completo: deduplica masivamente, detecta huecos, choque térmico y baño de hielo
    full_res, _ = get_analysis_service().analyze(
        xlsm_path,
        filename=xlsm_path.name,
        params=AnalysisParams(smooth_window=25),
    )
    dq = full_res.data_quality
    assert dq.raw_rows == 107364
    assert dq.exact_duplicate_rows_removed + dq.same_timestamp_rows_collapsed > 100000
    assert full_res.summary.valid_rows == 3124
    assert len(dq.time_gaps) >= 8
    assert dq.thermal_shock.detected is True
    assert dq.thermal_shock.suggested_end_time_s is not None
    assert 3800.0 <= dq.thermal_shock.suggested_end_time_s <= 4150.0
    assert dq.ice_bath_hint.detected is True
    assert dq.ice_bath_hint.suggested_substance_offset_c is not None
    assert abs(dq.ice_bath_hint.suggested_substance_offset_c - (-0.2241)) < 0.05
    assert dq.ice_bath_hint.suggested_bath_offset_c is not None
    assert abs(dq.ice_bath_hint.suggested_bath_offset_c - 0.2019) < 0.05
    assert len(dq.recommendations) >= 2

    # 3. Análisis recortando antes del baño de hielo: plateau continuo del ácido láurico
    trimmed_res, _ = get_analysis_service().analyze(
        xlsm_path,
        filename=xlsm_path.name,
        params=AnalysisParams(
            smooth_window=25,
            time_start_s=0.0,
            time_end_s=dq.thermal_shock.suggested_end_time_s,
        ),
    )
    assert trimmed_res.summary.mode == "cooling"
    assert trimmed_res.supercooling.detected is True
    assert trimmed_res.supercooling.min_point is not None
    assert abs(trimmed_res.supercooling.min_point.temperature_c - 41.87) < 0.25
    assert trimmed_res.liquidus is not None
    assert abs(trimmed_res.liquidus.temperature_c - 42.76) < 0.25
    assert trimmed_res.plateau.detected is True
    assert trimmed_res.plateau.duration_s is not None and trimmed_res.plateau.duration_s >= 500.0
    assert trimmed_res.latent_heat.peak_delta_t_c is not None
    assert 2.5 <= trimmed_res.latent_heat.peak_delta_t_c <= 4.5


def test_csv_upload_clean_and_semicolon_formats() -> None:
    # CSV limpio separado por punto y coma (formato Excel europeo/latino) con Numero_Lectura repetido
    lines = ["Numero_Lectura;timestamp;pt100_sustancia_c;pt100_bano_maria_c"]
    for i in range(60):
        t_sub = 60.0 - 0.35 * i
        t_bath = 58.0 - 0.35 * i
        row = f"{i + 1};2026-09-29T10:00:{i:02d};{t_sub:.3f};{t_bath:.3f}"
        lines.append(row)
        if i in (5, 10):
            # Repetir exactamente el par (Numero_Lectura, timestamp)
            lines.append(row)
            lines.append(row)
    csv_bytes = "\n".join(lines).encode("utf-8")

    inspect_resp = client.post(
        "/api/excel/inspect",
        files={"file": ("captura_arduino.csv", csv_bytes, "text/csv")},
    )
    assert inspect_resp.status_code == 200
    inspect_data = inspect_resp.json()
    assert inspect_data["file_format"] == "csv"
    assert inspect_data["suggested_mapping"]["reading_col"] == "Numero_Lectura"
    assert inspect_data["suggested_mapping"]["time_col"] == "timestamp"

    analyze_resp = client.post(
        "/api/excel/analyze",
        files={"file": ("captura_arduino.csv", csv_bytes, "text/csv")},
    )
    assert analyze_resp.status_code == 200
    payload = analyze_resp.json()
    assert payload["summary"]["valid_rows"] == 60
    assert payload["data_quality"]["exact_duplicate_rows_removed"] == 4


def test_unprocessable_files_return_structured_422_diagnostics() -> None:
    # 1. CSV con todos los timestamps congelados en el mismo segundo
    frozen_csv = "\n".join(
        ["Numero_Lectura,timestamp,pt100_sustancia_c,pt100_bano_maria_c"]
        + ["1,2026-09-29T12:00:00,42.5,40.1" for _ in range(50)]
    ).encode("utf-8")
    resp = client.post(
        "/api/excel/analyze",
        files={"file": ("congelado.csv", frozen_csv, "text/csv")},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert "detail" in body
    assert len(body["reasons"]) >= 1
    assert len(body["recommendations"]) >= 1

    # 2. CSV con fallos de desconexión MAX31865 (-242 °C en todas las filas)
    fault_csv = "\n".join(
        ["timestamp,pt100_sustancia_c,pt100_bano_maria_c"]
        + [f"{i},-242.02,988.7" for i in range(40)]
    ).encode("utf-8")
    resp2 = client.post(
        "/api/excel/analyze",
        files={"file": ("sensor_roto.csv", fault_csv, "text/csv")},
    )
    assert resp2.status_code == 422
    body2 = resp2.json()
    assert "Pt100" in body2["detail"]
    assert len(body2["recommendations"]) >= 1

    # 3. Extensión no soportada
    resp3 = client.post(
        "/api/excel/inspect",
        files={"file": ("archivo.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert resp3.status_code == 422
    assert "no soportado" in resp3.json()["detail"].lower()


def test_solid_dip_and_ocp_with_in_memory_reader_and_custom_exporter() -> None:
    """Verifica DIP/OCP/LSP inyectando un lector en memoria y un exportador NDJSON sin tocar el pipeline."""

    class InMemoryReader:
        def __init__(self, frame: pl.DataFrame) -> None:
            self._frame = frame

        def list_sheets(self, source: ExcelSource, filename: str | None = None) -> list[str]:
            return ["Memoria"]

        def read_table(
            self,
            source: ExcelSource,
            sheet_name: str | None = None,
            filename: str | None = None,
        ) -> tuple[pl.DataFrame, list[str], str]:
            return self._frame, ["Memoria"], "Memoria"

    class JsonLinesExporter:
        media_type = "application/x-ndjson"
        file_extension = "ndjson"

        def export(self, enriched_df: pl.DataFrame) -> bytes:
            return enriched_df.write_ndjson().encode("utf-8")

    synthetic = pl.DataFrame(
        {
            "tiempo_s": [float(i) for i in range(60)],
            "pt100_sustancia_c": [25.0 + 0.5 * i for i in range(60)],
            "pt100_bano_maria_c": [28.0 + 0.5 * i for i in range(60)],
        }
    )

    mapper = HeuristicColumnMapper()
    custom_service = ThermalAnalysisService(
        reader=InMemoryReader(synthetic),
        cleaner=Pt100PolarsCleaner(column_mapper=mapper),
        signal_processor=SavitzkyGolaySignalProcessor(),
        regime_classifier=TrendRegimeClassifier(),
        plateau_detector=DifferentialPlateauDetector(),
        phase_strategies={
            "cooling": CoolingPhaseStrategy(),
            "heating": HeatingPhaseStrategy(),
        },
        latent_heat_estimator=NewtonianLatentHeatEstimator(),
        calibration_evaluator=FixedPointCalibrationEvaluator(),
        quality_analyzer=ThermalDataQualityAnalyzer(),
        exporter=JsonLinesExporter(),
    )

    payload, media_type, ext = custom_service.export_analyzed(
        source=b"",
        filename="memoria.xlsx",
        params=AnalysisParams(smooth_window=7),
    )
    assert media_type == "application/x-ndjson"
    assert ext == "ndjson"
    assert b'"temp_substance"' in payload


def test_api_analyze_and_export_csv() -> None:
    resp = client.post(
        "/api/excel/analyze",
        data={
            "sample_id": "enfriamiento_pt100",
            "time_col": "tiempo_s",
            "mode": "auto",
            "reference_temp_c": "54.0",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["plateau"]["detected"] is True
    assert len(payload["series"]) > 100
    assert payload["data_quality"]["grade"] == "excellent"

    csv_resp = client.post(
        "/api/excel/export-csv",
        data={"sample_id": "calentamiento_fusion_pt100", "time_col": "tiempo_s"},
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    text = csv_resp.text
    assert "time_s,temp_substance,temp_bath,delta_t" in text
    assert "in_plateau" in text


def test_polars_dataset_cache_lru_and_ttl() -> None:
    import time
    from app.infrastructure.dataset_cache import InMemoryPolarsDatasetCache

    cache = InMemoryPolarsDatasetCache(max_entries=2, ttl_seconds=1.0)
    df = pl.DataFrame({"a": [1, 2, 3]})
    e1 = cache.put("f1.csv", "csv", ["CSV"], "CSV", df)
    e2 = cache.put("f2.csv", "csv", ["CSV"], "CSV", df)
    assert cache.size() == 2

    # Acceder a e1 lo vuelve el más reciente; al insertar e3 debe evictarse e2
    assert cache.get(e1.dataset_id) is not None
    e3 = cache.put("f3.csv", "csv", ["CSV"], "CSV", df)
    assert cache.get(e2.dataset_id) is None
    assert cache.get(e1.dataset_id) is not None
    assert cache.get(e3.dataset_id) is not None

    # Expiración por TTL
    time.sleep(1.1)
    assert cache.get(e1.dataset_id) is None
    assert cache.size() == 0


def test_api_dataset_id_cache_hit_and_expired_fallback() -> None:
    inspect_resp = client.post("/api/excel/inspect", data={"sample_id": "enfriamiento_pt100"})
    assert inspect_resp.status_code == 200
    dataset_id = inspect_resp.json()["dataset_id"]
    assert len(dataset_id) >= 16

    # Analizar usando únicamente dataset_id (sin re-enviar archivo ni sample_id)
    analyze_resp = client.post(
        "/api/excel/analyze",
        data={
            "dataset_id": dataset_id,
            "time_col": "tiempo_s",
            "time_start_s": "200",
            "time_end_s": "550",
        },
    )
    assert analyze_resp.status_code == 200
    body = analyze_resp.json()
    assert body["summary"]["cache_hit"] is True
    assert body["summary"]["time_window_start_s"] >= 200.0
    assert body["summary"]["time_window_end_s"] <= 550.0

    # Exportar CSV desde caché por dataset_id
    export_resp = client.post(
        "/api/excel/export-csv",
        data={"dataset_id": dataset_id, "time_col": "tiempo_s"},
    )
    assert export_resp.status_code == 200
    assert "time_s,temp_substance" in export_resp.text

    # dataset_id inexistente devuelve 404 DATASET_CACHE_EXPIRED
    expired_resp = client.post(
        "/api/excel/analyze",
        data={"dataset_id": "id_inexistente_12345"},
    )
    assert expired_resp.status_code == 404
    assert expired_resp.json()["detail"] == "DATASET_CACHE_EXPIRED"
