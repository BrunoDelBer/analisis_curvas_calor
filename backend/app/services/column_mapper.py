from __future__ import annotations

import re
import unicodedata
from typing import Literal

import polars as pl

from app.schemas import ColumnMapping


def normalize_header(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text).strip().lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "_", without_accents).strip("_")


def to_float_expr(col_name: str) -> pl.Expr:
    return (
        pl.col(col_name)
        .cast(pl.String)
        .str.strip_chars()
        .str.replace_all(",", ".")
        .cast(pl.Float64, strict=False)
    )


class HeuristicColumnMapper:
    """SRP: detecta heurísticamente columnas de tiempo, Numero_Lectura, Pt100 sustancia y Pt100 baño María."""

    _TIME_KEYWORDS = ("timestamp", "tiempo", "time", "fecha", "hora", "millis", "ms", "seg", "sec", "min")
    _READING_KEYWORDS = (
        "numero_lectura",
        "no_lectura",
        "num_lectura",
        "n_lectura",
        "lectura",
        "reading_number",
        "reading_id",
        "reading",
        "sample_no",
        "muestra_id",
    )
    _SUBSTANCE_KEYWORDS = (
        "sustancia",
        "muestra",
        "sample",
        "intern",
        "substance",
        "pt100_1",
        "pt100_sustancia",
        "rtd1",
        "rtd_1",
        "t1",
        "t_sustancia",
        "temp_sustancia",
        "temp1",
    )
    _BATH_KEYWORDS = (
        "bano",
        "bath",
        "maria",
        "agua",
        "water",
        "medio",
        "extern",
        "pt100_2",
        "pt100_bano",
        "rtd2",
        "rtd_2",
        "t2",
        "t_bano",
        "temp_bano",
        "temp2",
    )

    def suggest_mapping(self, columns: list[str]) -> ColumnMapping:
        normalized = [(col, normalize_header(col)) for col in columns]
        used: set[str] = set()

        # Detectar Numero_Lectura explícitamente primero para evitar que se confunda con tiempo
        reading_col = self._find_best(normalized, self._READING_KEYWORDS, used)
        if reading_col:
            used.add(reading_col)

        time_col = self._find_best(normalized, self._TIME_KEYWORDS, used)
        if time_col:
            used.add(time_col)

        substance_col = self._find_best(normalized, self._SUBSTANCE_KEYWORDS, used)
        if substance_col:
            used.add(substance_col)

        bath_col = self._find_best(normalized, self._BATH_KEYWORDS, used)
        if bath_col:
            used.add(bath_col)

        remaining = [c for c in columns if c not in used]
        if time_col is None and remaining:
            time_col = remaining.pop(0)
        elif time_col is None and reading_col is not None:
            # Si no existe timestamp pero sí Numero_Lectura, usarlo como eje temporal fallback
            time_col = reading_col
            reading_col = None

        if substance_col is None and remaining:
            substance_col = remaining.pop(0)
        if bath_col is None and remaining:
            bath_col = remaining.pop(0)

        return ColumnMapping(
            time_col=time_col,
            reading_col=reading_col,
            substance_col=substance_col,
            bath_col=bath_col,
        )

    def detect_time_unit(
        self,
        df: pl.DataFrame,
        time_col: str | None,
    ) -> Literal["s", "ms", "min", "datetime"]:
        if not time_col or time_col not in df.columns:
            return "s"

        dtype = df.schema[time_col]
        if dtype in (pl.Datetime, pl.Date, pl.Time) or isinstance(dtype, (pl.Datetime, pl.Duration)):
            return "datetime"

        norm = normalize_header(time_col)
        if "ms" in norm.split("_") or "milli" in norm or "miliseg" in norm:
            return "ms"
        if "min" in norm.split("_") or "minut" in norm:
            return "min"

        sample_vals = df.get_column(time_col).drop_nulls().head(10).to_list()
        if sample_vals and isinstance(sample_vals[0], str):
            sample_str = sample_vals[0].strip()
            if ":" in sample_str or "-" in sample_str or "/" in sample_str:
                return "datetime"

        try:
            diffs = (
                df.select(to_float_expr(time_col).alias("t"))
                .drop_nulls()
                .select(pl.col("t").diff().drop_nulls().filter(pl.col("t").diff() > 0).median())
                .item()
            )
            if diffs is not None and float(diffs) >= 100.0:
                return "ms"
        except Exception:
            pass

        return "s"

    @staticmethod
    def _find_best(
        normalized: list[tuple[str, str]],
        keywords: tuple[str, ...],
        exclude: set[str],
    ) -> str | None:
        best_col = None
        best_score = 0
        for orig, norm in normalized:
            if orig in exclude:
                continue
            score = 0
            for kw in keywords:
                if norm == kw:
                    score = max(score, 120)
                elif kw in norm:
                    score = max(score, 60 + len(kw))
            if score > best_score:
                best_score = score
                best_col = orig
        return best_col
