from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.constants import DEFAULT_PERIODO
from ..infra.paths import default_runs_dir
from ..shared.models import NivelAcademico, PeriodoAcademico


class FileConfig(BaseModel):
    """Schema del archivo JSON de configuración. Todos los campos son opcionales."""

    model_config = ConfigDict(extra="ignore")

    api_url: str | None = None
    api_key: str | None = None
    batch_size: int | None = None
    timeout: int | None = None
    max_retries: int | None = None
    codigos_materias: list[str] | None = None
    nrc_individual: int | None = None
    scrape_monitorias: bool | None = None
    send_to_api: bool | None = None
    save_local: bool | None = None
    output_dir: Path | None = None
    datos_periodo: PeriodoAcademico | None = None
    datos_nivel: NivelAcademico | None = None

    @field_validator("codigos_materias", mode="before")
    @classmethod
    def _split_codigos(cls, v: Any) -> list[str] | None:
        if isinstance(v, str):
            return [c.strip().upper() for c in v.replace(",", " ").split() if c]
        return v


class ScrapperConfig(BaseModel):
    api_url: str
    api_key: str | None
    batch_size: int = 500
    timeout: int = 300
    max_retries: int = 3
    codigos_materias: list[str] | None = None
    nrc_individual: int | None = None
    scrape_monitorias: bool = True
    send_to_api: bool = True
    save_local: bool = True
    output_dir: Path = Field(default_factory=default_runs_dir)
    datos_periodo: PeriodoAcademico = DEFAULT_PERIODO
    datos_nivel: NivelAcademico = "PR"
