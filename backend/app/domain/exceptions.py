from __future__ import annotations

from typing import Any


class UnprocessableDatasetError(ValueError):
    """Excepción de dominio estructurada para explicar por qué un archivo no puede procesarse."""

    def __init__(
        self,
        detail: str,
        reasons: list[str] | None = None,
        recommendations: list[str] | None = None,
        diagnostics: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.reasons = reasons or [detail]
        self.recommendations = recommendations or []
        self.diagnostics = diagnostics or {}
