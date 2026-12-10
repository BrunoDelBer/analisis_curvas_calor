"""Composition Root (DIP): ensambla implementaciones concretas y expone dependencias para FastAPI."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.domain.interfaces import (
    DatasetCacheRepository,
    SampleCatalogRepository,
    TabularDataReader,
)
from app.infrastructure.csv_reader import PolarsCsvReader
from app.infrastructure.dataset_cache import InMemoryPolarsDatasetCache
from app.infrastructure.excel_reader import PolarsExcelReader
from app.infrastructure.sample_repository import FileSystemSampleRepository
from app.infrastructure.tabular_reader_registry import CompositeTabularReader
from app.schemas import SampleFileInfo
from app.services.calibration_evaluator import FixedPointCalibrationEvaluator
from app.services.column_mapper import HeuristicColumnMapper
from app.services.csv_exporter import PolarsCsvExporter
from app.services.data_quality_analyzer import ThermalDataQualityAnalyzer
from app.services.latent_heat_estimator import NewtonianLatentHeatEstimator
from app.services.phase_strategies import CoolingPhaseStrategy, HeatingPhaseStrategy
from app.services.plateau_detector import DifferentialPlateauDetector
from app.services.signal_processor import SavitzkyGolaySignalProcessor, TrendRegimeClassifier
from app.services.thermal_cleaner import Pt100PolarsCleaner
from app.services.thermal_pipeline import ExcelInspectionService, ThermalAnalysisService

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = BASE_DIR / "sample_data"

DEFAULT_SAMPLE_CATALOG: dict[str, SampleFileInfo] = {
    "laurico_puro_esp32": SampleFileInfo(
        id="laurico_puro_esp32",
        name="Ácido Láurico Puro — Real Arduino (.xlsm)",
        filename="ejemplo_29Sep2026.xlsm",
        mode="cooling",
        description=(
            "Ensayo real capturado desde Arduino/ESP32 (.xlsm, 107,364 filas con 97 % duplicadas, "
            "10 huecos de adquisición y baño de hielo final a 0 °C)."
        ),
        expected_reference_c=43.2,
    ),
    "enfriamiento_pt100": SampleFileInfo(
        id="enfriamiento_pt100",
        name="Enfriamiento / Solidificación Simulado (.xlsx)",
        filename="enfriamiento_esp32_pt100.xlsx",
        mode="cooling",
        description=(
            "Curva limpia de solidificación en baño María con sobreenfriamiento, recalescencia, "
            "plateau de calor latente (~54.0 °C) y enfriamiento sólido posterior."
        ),
        expected_reference_c=54.0,
    ),
    "calentamiento_fusion_pt100": SampleFileInfo(
        id="calentamiento_fusion_pt100",
        name="Calentamiento / Fusión Simulado (.xlsx)",
        filename="calentamiento_fusion_esp32_pt100.xlsx",
        mode="heating",
        description=(
            "Curva limpia de fusión en baño María mostrando inicio de fusión (solidus ~52.8 °C), "
            "meseta endotérmica y punto de liquidus (~54.2 °C) al desaparecer el último cristal."
        ),
        expected_reference_c=54.2,
    ),
}


@lru_cache(maxsize=1)
def get_tabular_reader() -> TabularDataReader:
    return CompositeTabularReader(
        excel_reader=PolarsExcelReader(),
        csv_reader=PolarsCsvReader(),
    )


@lru_cache(maxsize=1)
def get_dataset_cache() -> DatasetCacheRepository:
    return InMemoryPolarsDatasetCache(max_entries=12, ttl_seconds=1800.0)


@lru_cache(maxsize=1)
def get_sample_repository() -> SampleCatalogRepository:
    return FileSystemSampleRepository(sample_dir=SAMPLE_DIR, catalog=DEFAULT_SAMPLE_CATALOG)


@lru_cache(maxsize=1)
def get_inspection_service() -> ExcelInspectionService:
    return ExcelInspectionService(
        reader=get_tabular_reader(),
        column_mapper=HeuristicColumnMapper(),
        dataset_cache=get_dataset_cache(),
    )


@lru_cache(maxsize=1)
def get_analysis_service() -> ThermalAnalysisService:
    mapper = HeuristicColumnMapper()
    return ThermalAnalysisService(
        reader=get_tabular_reader(),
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
        exporter=PolarsCsvExporter(),
    )
