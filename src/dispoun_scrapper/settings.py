from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from typing import Any

from .paths import default_config_file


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


def apply_overrides(config_obj: Any, overrides: dict[str, Any]):
    """Aplica overrides tipo dict a un dataclass (sin mutar el original)."""
    normalized: dict[str, Any] = dict(overrides)

    if "output_dir" in normalized and isinstance(normalized["output_dir"], str):
        normalized["output_dir"] = Path(normalized["output_dir"])

    if "codigos_materias" in normalized and isinstance(normalized["codigos_materias"], str):
        raw = normalized["codigos_materias"].strip()
        normalized["codigos_materias"] = [c.strip().upper() for c in raw.replace(",", " ").split() if c]

    fields = {k: v for k, v in normalized.items() if hasattr(config_obj, k) and v is not None}
    return replace(config_obj, **fields)
