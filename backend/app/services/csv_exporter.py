from __future__ import annotations

import polars as pl


class PolarsCsvExporter:
    """SRP / OCP: serializa un DataFrame enriquecido de Polars a CSV UTF-8."""

    media_type: str = "text/csv; charset=utf-8"
    file_extension: str = "csv"

    def export(self, enriched_df: pl.DataFrame) -> bytes:
        return enriched_df.write_csv().encode("utf-8")
