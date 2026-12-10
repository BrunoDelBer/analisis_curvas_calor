from __future__ import annotations

from pathlib import Path

from app.schemas import SampleFileInfo


class FileSystemSampleRepository:
    """SRP: gestiona el catálogo de archivos Excel de ejemplo en disco."""

    def __init__(self, sample_dir: Path, catalog: dict[str, SampleFileInfo]) -> None:
        self._sample_dir = sample_dir
        self._catalog = catalog

    @property
    def sample_dir(self) -> Path:
        return self._sample_dir

    def list_samples(self) -> list[SampleFileInfo]:
        return [
            info
            for info in self._catalog.values()
            if (self._sample_dir / info.filename).exists()
        ]

    def resolve_sample(self, sample_id: str) -> tuple[Path, str]:
        info = self._catalog.get(sample_id)
        if info is None:
            raise KeyError(f"Muestra desconocida: '{sample_id}'.")
        path = self._sample_dir / info.filename
        if not path.exists():
            raise FileNotFoundError(
                f"Archivo de muestra no encontrado en disco: {info.filename}. Ejecuta generate_sample_data.py."
            )
        return path, info.filename
