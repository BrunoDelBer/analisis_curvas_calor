from __future__ import annotations

import platform
from pathlib import Path
from typing import Annotated, Literal

import polars as pl
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response

from app.dependencies import (
    get_analysis_service,
    get_dataset_cache,
    get_inspection_service,
    get_sample_repository,
)
from app.domain.exceptions import UnprocessableDatasetError
from app.domain.interfaces import (
    CachedTableEntry,
    DatasetCacheRepository,
    ExcelSource,
    SampleCatalogRepository,
)
from app.schemas import (
    AnalysisParams,
    ExcelInspectResponse,
    HealthResponse,
    SampleFileInfo,
    ThermalAnalysisResponse,
    UnprocessableFileResponse,
)
from app.services.thermal_pipeline import ExcelInspectionService, ThermalAnalysisService

router = APIRouter(prefix="/api", tags=["thermal-analysis"])


def _unprocessable_response(exc: UnprocessableDatasetError) -> JSONResponse:
    payload = UnprocessableFileResponse(
        detail=exc.detail,
        reasons=exc.reasons,
        recommendations=exc.recommendations,
        diagnostics=exc.diagnostics,
    )
    return JSONResponse(status_code=422, content=payload.model_dump())


async def _resolve_source(
    file: UploadFile | None,
    sample_id: str | None,
    sample_repo: SampleCatalogRepository,
) -> tuple[ExcelSource, str]:
    if file is not None and file.filename:
        data = await file.read()
        if not data:
            raise UnprocessableDatasetError(
                detail="El archivo subido está vacío (0 bytes).",
                reasons=["El archivo seleccionado no contiene datos."],
                recommendations=["Verifica que el archivo guardado desde Excel o Arduino no esté vacío."],
            )
        return data, file.filename

    if sample_id:
        try:
            return sample_repo.resolve_sample(sample_id)
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    raise HTTPException(
        status_code=400,
        detail="Debes proporcionar un archivo (.xlsx, .xlsm, .xls o .csv), un 'sample_id' o un 'dataset_id' válido.",
    )


async def _resolve_cached_or_source(
    dataset_id: str | None,
    sheet_name: str | None,
    file: UploadFile | None,
    sample_id: str | None,
    dataset_cache: DatasetCacheRepository,
    sample_repo: SampleCatalogRepository,
) -> tuple[CachedTableEntry | None, ExcelSource | None, str]:
    if dataset_id:
        cached = dataset_cache.get(dataset_id, sheet_name=sheet_name)
        if cached is not None:
            return cached, None, cached.filename
        if (file is None or not file.filename) and not sample_id:
            raise HTTPException(status_code=404, detail="DATASET_CACHE_EXPIRED")

    source, filename = await _resolve_source(file, sample_id, sample_repo)
    return None, source, filename


def _parse_analysis_params(
    sheet_name: str | None = Form(default=None),
    time_col: str | None = Form(default=None),
    reading_col: str | None = Form(default=None),
    substance_col: str | None = Form(default=None),
    bath_col: str | None = Form(default=None),
    time_unit: Literal["auto", "s", "ms", "min", "datetime"] = Form(default="auto"),
    mode: Literal["auto", "cooling", "heating"] = Form(default="auto"),
    smooth_window: int = Form(default=15),
    plateau_slope_threshold_c_per_min: float | None = Form(default=None),
    min_plateau_duration_s: float = Form(default=15.0),
    time_start_s: float | None = Form(default=None),
    time_end_s: float | None = Form(default=None),
    gap_threshold_s: float = Form(default=10.0),
    dedup_strategy: Literal["median", "first", "mean"] = Form(default="median"),
    reference_temp_c: float | None = Form(default=None),
    substance_offset_c: float = Form(default=0.0),
    bath_offset_c: float = Form(default=0.0),
    max_chart_points: int = Form(default=2500),
) -> AnalysisParams:
    return AnalysisParams(
        sheet_name=sheet_name or None,
        time_col=time_col or None,
        reading_col=reading_col or None,
        substance_col=substance_col or None,
        bath_col=bath_col or None,
        time_unit=time_unit,
        mode=mode,
        smooth_window=smooth_window,
        plateau_slope_threshold_c_per_min=plateau_slope_threshold_c_per_min,
        min_plateau_duration_s=min_plateau_duration_s,
        time_start_s=time_start_s,
        time_end_s=time_end_s,
        gap_threshold_s=gap_threshold_s,
        dedup_strategy=dedup_strategy,
        reference_temp_c=reference_temp_c,
        substance_offset_c=substance_offset_c,
        bath_offset_c=bath_offset_c,
        max_chart_points=max_chart_points,
    )


@router.get("/health", response_model=HealthResponse)
def health(
    dataset_cache: Annotated[DatasetCacheRepository, Depends(get_dataset_cache)],
) -> HealthResponse:
    return HealthResponse(
        status="ok",
        python_version=platform.python_version(),
        polars_version=pl.__version__,
        cached_datasets=dataset_cache.size(),
    )


@router.get("/samples", response_model=list[SampleFileInfo])
def list_samples(
    sample_repo: Annotated[SampleCatalogRepository, Depends(get_sample_repository)],
) -> list[SampleFileInfo]:
    return sample_repo.list_samples()


@router.post("/excel/inspect", response_model=ExcelInspectResponse)
async def inspect_excel_endpoint(
    inspection_service: Annotated[ExcelInspectionService, Depends(get_inspection_service)],
    sample_repo: Annotated[SampleCatalogRepository, Depends(get_sample_repository)],
    file: UploadFile | None = File(default=None),
    sample_id: str | None = Form(default=None),
    sheet_name: str | None = Form(default=None),
) -> ExcelInspectResponse | JSONResponse:
    try:
        source, filename = await _resolve_source(file, sample_id, sample_repo)
        return inspection_service.inspect(source, filename=filename, sheet_name=sheet_name)
    except UnprocessableDatasetError as exc:
        return _unprocessable_response(exc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error leyendo el archivo: {exc}") from exc


@router.post("/excel/analyze", response_model=ThermalAnalysisResponse)
async def analyze_excel_endpoint(
    analysis_service: Annotated[ThermalAnalysisService, Depends(get_analysis_service)],
    dataset_cache: Annotated[DatasetCacheRepository, Depends(get_dataset_cache)],
    sample_repo: Annotated[SampleCatalogRepository, Depends(get_sample_repository)],
    params: Annotated[AnalysisParams, Depends(_parse_analysis_params)],
    file: UploadFile | None = File(default=None),
    sample_id: str | None = Form(default=None),
    dataset_id: str | None = Form(default=None),
) -> ThermalAnalysisResponse | JSONResponse:
    try:
        cached_entry, source, filename = await _resolve_cached_or_source(
            dataset_id=dataset_id,
            sheet_name=params.sheet_name,
            file=file,
            sample_id=sample_id,
            dataset_cache=dataset_cache,
            sample_repo=sample_repo,
        )
        result, _ = analysis_service.analyze(
            source,
            filename=filename,
            params=params,
            cached_entry=cached_entry,
        )
        return result
    except UnprocessableDatasetError as exc:
        return _unprocessable_response(exc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error analizando los datos térmicos: {exc}") from exc


@router.post("/excel/export-csv")
async def export_csv_endpoint(
    analysis_service: Annotated[ThermalAnalysisService, Depends(get_analysis_service)],
    dataset_cache: Annotated[DatasetCacheRepository, Depends(get_dataset_cache)],
    sample_repo: Annotated[SampleCatalogRepository, Depends(get_sample_repository)],
    params: Annotated[AnalysisParams, Depends(_parse_analysis_params)],
    file: UploadFile | None = File(default=None),
    sample_id: str | None = Form(default=None),
    dataset_id: str | None = Form(default=None),
) -> Response:
    try:
        cached_entry, source, filename = await _resolve_cached_or_source(
            dataset_id=dataset_id,
            sheet_name=params.sheet_name,
            file=file,
            sample_id=sample_id,
            dataset_cache=dataset_cache,
            sample_repo=sample_repo,
        )
        payload, media_type, ext = analysis_service.export_analyzed(
            source,
            filename=filename,
            params=params,
            cached_entry=cached_entry,
        )
        stem = Path(filename).stem
        return Response(
            content=payload,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{stem}_analisis_termico.{ext}"'},
        )
    except UnprocessableDatasetError as exc:
        return _unprocessable_response(exc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error exportando CSV: {exc}") from exc
