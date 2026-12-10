from __future__ import annotations

import io
from pathlib import Path

import polars as pl

from app.domain.exceptions import UnprocessableDatasetError
from app.domain.interfaces import ExcelSource


class PolarsCsvReader:
    """SRP / OCP / LSP: lee archivos CSV/TSV con autodetección de codificación y delimitador."""

    _CANDIDATE_ENCODINGS = ("utf-8-sig", "utf-8", "latin-1")
    _CANDIDATE_SEPARATORS = (",", ";", "\t")

    def list_sheets(self, source: ExcelSource, filename: str | None = None) -> list[str]:
        return ["CSV"]

    def read_table(
        self,
        source: ExcelSource,
        sheet_name: str | None = None,
        filename: str | None = None,
    ) -> tuple[pl.DataFrame, list[str], str]:
        raw_bytes = source.read_bytes() if isinstance(source, Path) else source
        if not raw_bytes or not raw_bytes.strip():
            raise UnprocessableDatasetError(
                detail="El archivo CSV está vacío.",
                reasons=["No se encontraron datos dentro del archivo CSV."],
                recommendations=[
                    "Verifica que el sketch de Arduino/ESP32 o el script de captura haya escrito encabezados y filas antes de cerrar el archivo."
                ],
            )

        decoded = self._decode_bytes(raw_bytes)
        separator = self._detect_separator(decoded)

        try:
            df = pl.read_csv(
                io.BytesIO(decoded.encode("utf-8")),
                separator=separator,
                infer_schema_length=2000,
                truncate_ragged_lines=True,
                try_parse_dates=False,
            )
        except Exception as exc:
            raise UnprocessableDatasetError(
                detail=f"No se pudo interpretar la estructura del archivo CSV: {exc}",
                reasons=[
                    f"Error de parseo CSV usando separador '{separator}': {exc}",
                ],
                recommendations=[
                    "Comprueba que todas las filas tengan el mismo número de columnas y delimitador consistente (',' o ';').",
                    "Evita líneas de texto libre o mensajes de depuración serial ('Inicializando MAX31865...') al inicio del CSV.",
                ],
            ) from exc

        if df.width < 3:
            raise UnprocessableDatasetError(
                detail=f"El archivo CSV solo tiene {df.width} columna(s); se requieren al menos 3 (tiempo, Pt100 sustancia y Pt100 baño María).",
                reasons=[
                    f"Columnas detectadas: {df.columns} (separador detectado: '{separator}').",
                ],
                recommendations=[
                    "Asegúrate de incluir columnas separadas para tiempo/timestamp, temperatura de la sustancia y temperatura del baño María.",
                    "Si el archivo usa punto y coma (;) o tabulaciones, verifica que los encabezados usen el mismo separador que las filas.",
                ],
                diagnostics={"detected_columns": list(df.columns), "raw_rows": df.height},
            )

        renamed = {
            col: (str(col).strip() or f"col_{idx + 1}")
            for idx, col in enumerate(df.columns)
        }
        return df.rename(renamed), ["CSV"], "CSV"

    def _decode_bytes(self, raw_bytes: bytes) -> str:
        for enc in self._CANDIDATE_ENCODINGS:
            try:
                return raw_bytes.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw_bytes.decode("latin-1", errors="replace")

    def _detect_separator(self, text: str) -> str:
        sample_lines = [line for line in text.splitlines()[:15] if line.strip()]
        if not sample_lines:
            return ","

        header = sample_lines[0]
        best_sep = ","
        best_score = -1
        for sep in self._CANDIDATE_SEPARATORS:
            header_cols = header.count(sep)
            if header_cols == 0:
                continue
            consistent = sum(1 for ln in sample_lines[1:] if ln.count(sep) == header_cols)
            score = header_cols * 10 + consistent * 5
            if score > best_score:
                best_score = score
                best_sep = sep
        return best_sep
