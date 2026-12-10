from __future__ import annotations

from pathlib import Path
from typing import Literal

import polars as pl

from app.domain.exceptions import UnprocessableDatasetError
from app.domain.interfaces import ExcelSource, TabularDataReader

SUPPORTED_EXTENSIONS = {".xlsx", ".xlsm", ".xls", ".csv", ".tsv"}


def detect_file_format(
    source: ExcelSource,
    filename: str | None = None,
) -> Literal["xlsx", "xlsm", "xls", "csv"]:
    name = filename or (source.name if isinstance(source, Path) else "")
    ext = Path(name).suffix.lower()
    if ext == ".xlsx":
        return "xlsx"
    if ext == ".xlsm":
        return "xlsm"
    if ext == ".xls":
        return "xls"
    if ext in (".csv", ".tsv"):
        return "csv"

    # Inspección por bytes mágicos si no vino extensión
    head = source.read_bytes()[:8] if isinstance(source, Path) else source[:8]
    if head.startswith(b"PK\x03\x04"):
        return "xlsx"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "xls"
    return "csv"


class CompositeTabularReader:
    """OCP / DIP: despacha la lectura hacia el lector adecuado (.xlsx/.xlsm/.xls vs .csv)."""

    def __init__(
        self,
        excel_reader: TabularDataReader,
        csv_reader: TabularDataReader,
    ) -> None:
        self._excel_reader = excel_reader
        self._csv_reader = csv_reader

    def _select_reader(self, source: ExcelSource, filename: str | None = None) -> TabularDataReader:
        name = filename or (source.name if isinstance(source, Path) else "")
        ext = Path(name).suffix.lower()
        if ext and ext not in SUPPORTED_EXTENSIONS:
            raise UnprocessableDatasetError(
                detail=f"Formato de archivo no soportado: '{ext}'.",
                reasons=[f"La extensión '{ext}' no corresponde a un archivo Excel ni CSV compatible."],
                recommendations=[
                    "Sube un archivo con extensión .xlsx, .xlsm, .xls o .csv.",
                    "Si tus datos vienen en .txt o salida serial cruda, guárdalos como .csv con encabezados separados por comas.",
                ],
            )
        fmt = detect_file_format(source, filename=filename)
        return self._csv_reader if fmt == "csv" else self._excel_reader

    def list_sheets(self, source: ExcelSource, filename: str | None = None) -> list[str]:
        return self._select_reader(source, filename=filename).list_sheets(source, filename=filename)

    def read_table(
        self,
        source: ExcelSource,
        sheet_name: str | None = None,
        filename: str | None = None,
    ) -> tuple[pl.DataFrame, list[str], str]:
        return self._select_reader(source, filename=filename).read_table(
            source,
            sheet_name=sheet_name,
            filename=filename,
        )
