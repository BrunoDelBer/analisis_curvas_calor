"""Punto de entrada de la aplicación FastAPI (ensamble mínimo sin lógica de negocio)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as thermal_router
from app.dependencies import SAMPLE_DIR


def create_app() -> FastAPI:
    application = FastAPI(
        title="API Análisis de Temperatura — Curvas de Calibración (Polars)",
        version="0.2.0",
        description=(
            "Backend SOLID en Python + Polars para analizar curvas térmicas de calibración y cambio de fase "
            "capturadas con ESP32 y dos sensores RTD Pt100 (sustancia y baño María)."
        ),
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(thermal_router)
    return application


app = create_app()

__all__ = ["SAMPLE_DIR", "app", "create_app"]
