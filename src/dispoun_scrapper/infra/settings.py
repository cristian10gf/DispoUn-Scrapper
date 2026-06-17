from __future__ import annotations

import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .paths import default_config_file

if TYPE_CHECKING:
    from ..run.config import ScrapperConfig


def load_json_file(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("El archivo de configuración debe contener un objeto JSON")
    return data


def resolve_default_config_path(explicit: Path | None) -> Path | None:
    if explicit is not None:
        return explicit
    candidate = default_config_file()
    return candidate if candidate.exists() else None


def env(name: str) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else None


def apply_overrides(config_obj: ScrapperConfig, raw: dict[str, Any]) -> ScrapperConfig:
    """Valida raw contra FileConfig e inyecta los campos presentes en config_obj."""
    from ..run.config import FileConfig

    fc = FileConfig.model_validate(raw)
    return config_obj.model_copy(update=fc.model_dump(exclude_none=True))
