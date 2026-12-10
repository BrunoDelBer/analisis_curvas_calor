from __future__ import annotations

import io
from typing import Any

import openpyxl
import polars as pl

from app.domain.exceptions import UnprocessableDatasetError
from app.domain.interfaces import ExcelSource


class PolarsExcelReader:
    """SRP: lee archivos Excel (.xlsx, .xlsm, .xls) a DataFrames de Polars con respaldo en openpyxl."""

    def list_sheets(self, source: ExcelSource, filename: str | None = None) -> list[str]:
        file_obj: Any = io.BytesIO(source) if isinstance(source, bytes) else source
        try:
            wb = openpyxl.load_workbook(file_obj, read_only=True, data_only=True)
        except Exception as exc:
            # Fallback para .xls antiguo vía fastexcel si openpyxl no soporta BIFF
            try:
                import fastexcel

                raw = source if isinstance(source, bytes) else source.read_bytes()
                return list(fastexcel.read_excel(raw).sheet_names)
            except Exception:
                raise UnprocessableDatasetError(
                    detail=f"No se pudo abrir el archivo Excel: {exc}",
                    reasons=[f"El archivo Excel parece corrupto, protegido con contraseña o incompatible: {exc}"],
                    recommendations=[
                        "Abre el archivo en Excel y guárdalo nuevamente como 'Libro de Excel (.xlsx)' o 'CSV UTF-8 (.csv)'.",
                        "Asegúrate de que el archivo no esté bloqueado ni abierto en modo exclusivo por una macro VBA.",
                    ],
                ) from exc
        try:
            return list(wb.sheetnames)
        finally:
            wb.close()

    def read_table(
        self,
        source: ExcelSource,
        sheet_name: str | None = None,
        filename: str | None = None,
    ) -> tuple[pl.DataFrame, list[str], str]:
        sheet_names = self.list_sheets(source, filename=filename)
        if not sheet_names:
            raise UnprocessableDatasetError(
                detail="El archivo Excel no contiene ninguna hoja.",
                reasons=["El libro de Excel está vacío o no tiene hojas visibles."],
                recommendations=["Verifica que el archivo tenga al menos una hoja con encabezados y lecturas."],
            )

        selected_sheet = sheet_name if sheet_name in sheet_names else sheet_names[0]

        def _load(engine: str) -> pl.DataFrame:
            file_obj: Any = io.BytesIO(source) if isinstance(source, bytes) else source
            return pl.read_excel(file_obj, sheet_name=selected_sheet, engine=engine)

        try:
            df = _load("calamine")
        except Exception:
            try:
                df = _load("openpyxl")
            except Exception as exc:
                raise UnprocessableDatasetError(
                    detail=f"Error al leer la hoja '{selected_sheet}' del archivo Excel: {exc}",
                    reasons=[f"No fue posible extraer datos tabulares de la hoja '{selected_sheet}'."],
                    recommendations=[
                        "Comprueba que la primera fila de la hoja contenga los encabezados de columna.",
                        "Si la hoja proviene de una macro .xlsm con formato complejo, exporta esa hoja a .xlsx o .csv.",
                    ],
                ) from exc

        if df.width < 3:
            raise UnprocessableDatasetError(
                detail=f"La hoja '{selected_sheet}' solo tiene {df.width} columna(s); se requieren al menos 3.",
                reasons=[f"Columnas encontradas en '{selected_sheet}': {df.columns}."],
                recommendations=[
                    "Selecciona otra hoja del libro o verifica que existan columnas para tiempo/timestamp, Pt100 sustancia y Pt100 baño María.",
                ],
                diagnostics={"detected_columns": list(df.columns), "raw_rows": df.height},
            )

        renamed = {
            col: (str(col).strip() or f"col_{idx + 1}")
            for idx, col in enumerate(df.columns)
        }
        return df.rename(renamed), sheet_names, selected_sheet
