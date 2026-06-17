"""Cargador de archivos JSON del scrapper."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, time
from pathlib import Path
from typing import Any, ClassVar

import pandas as pd
import streamlit as st

from ...infra.paths import default_runs_dir


def deduplicate_records(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not data:
        return data
    seen: dict[tuple, dict[str, Any]] = {}
    for record in data:
        key_items = []
        for k, v in sorted(record.items()):
            if isinstance(v, list):
                key_items.append((k, tuple(v) if v else ()))
            elif isinstance(v, dict):
                key_items.append((k, tuple(sorted(v.items()))))
            else:
                key_items.append((k, v))
        key = tuple(key_items)
        if key not in seen:
            seen[key] = record
    return list(seen.values())


@dataclass
class ScrapperData:
    raw_data: list[dict[str, Any]]
    df: pd.DataFrame = field(default_factory=pd.DataFrame)
    filename: str = ""
    loaded_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self):
        if self.raw_data and self.df.empty:
            self.df = pd.DataFrame(self.raw_data)
            self._normalize_columns()

    def _normalize_columns(self):
        if self.df.empty:
            return
        for col in ["hora_inicio", "hora_fin"]:
            if col in self.df.columns:
                self.df[col] = self.df[col].apply(self._format_time)
        for col in ["fecha_inicio", "fecha_fin"]:
            if col in self.df.columns:
                self.df[col] = pd.to_datetime(self.df[col], errors="coerce")
        for col in ["nrc", "grupo", "matriculados", "cupos", "id_materia", "piso"]:
            if col in self.df.columns:
                self.df[col] = pd.to_numeric(self.df[col], errors="coerce")

    @staticmethod
    def _format_time(value: Any) -> str:
        if pd.isna(value):
            return ""
        if isinstance(value, time):
            return value.strftime("%H:%M")
        if isinstance(value, str):
            if len(value) == 8 and value.count(":") == 2:
                return value[:5]
            return value
        return str(value)

    @property
    def total_registros(self) -> int:
        return len(self.df)

    @property
    def conjuntos(self) -> list[str]:
        if "codigo_conjunto" in self.df.columns:
            return sorted(self.df["codigo_conjunto"].dropna().unique().tolist())
        return []

    @property
    def materias(self) -> list[str]:
        if "nombre_materia" in self.df.columns:
            return sorted(self.df["nombre_materia"].dropna().unique().tolist())
        return []

    @property
    def profesores(self) -> list[str]:
        if "profesor" in self.df.columns:
            return sorted(self.df["profesor"].dropna().unique().tolist())
        return []

    @property
    def salones(self) -> list[str]:
        if "nombre_salon" in self.df.columns:
            return sorted(self.df["nombre_salon"].dropna().unique().tolist())
        return []

    @property
    def bloques(self) -> list[str]:
        if "nombre_bloque" in self.df.columns:
            return sorted(self.df["nombre_bloque"].dropna().unique().tolist())
        return []

    @property
    def nrcs(self) -> list[int]:
        if "nrc" in self.df.columns:
            return sorted(self.df["nrc"].dropna().astype(int).unique().tolist())
        return []


@st.cache_data(show_spinner="Cargando datos…")
def _parse_file(path: str, _mtime: float) -> ScrapperData:
    # _mtime invalida la caché cuando el archivo cambia.
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("El archivo debe contener una lista de horarios")
    return ScrapperData(raw_data=deduplicate_records(data), filename=Path(path).name)


class DataLoader:
    SUPPORTED_EXTENSIONS: ClassVar[set[str]] = {".json"}

    @classmethod
    def load_file(cls, file_path: str | Path) -> ScrapperData:
        path = Path(file_path) if isinstance(file_path, str) else file_path
        if not path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {path}")
        if path.suffix.lower() not in cls.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Extensión no soportada: {path.suffix}")
        return _parse_file(str(path), path.stat().st_mtime)

    @classmethod
    def load_from_bytes(cls, content: bytes, filename: str) -> ScrapperData:
        data = json.loads(content.decode("utf-8"))
        if not isinstance(data, list):
            raise ValueError("El archivo debe contener una lista de horarios")
        data = deduplicate_records(data)
        return ScrapperData(raw_data=data, filename=filename)

    @classmethod
    def get_sample_files(cls, directory: str | Path | None = None) -> list[Path]:
        dir_path = Path(directory) if directory is not None else default_runs_dir()
        if not dir_path.exists():
            return []

        # runs/<run_id>/horarios_*.json
        files = list(dir_path.glob("*/horarios_*.json"))
        # Compatibilidad: runs/<run_id>/horarios.json
        files.extend(list(dir_path.glob("*/horarios.json")))
        # Compatibilidad: cualquier JSON directo dentro del dir
        files.extend(list(dir_path.glob("horarios_*.json")))

        unique = {f.resolve() for f in files if f.is_file()}
        return sorted(unique, key=lambda x: x.stat().st_mtime, reverse=True)
