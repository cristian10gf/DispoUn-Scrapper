from __future__ import annotations

from pathlib import Path

from platformdirs import user_config_path, user_state_path


def default_runs_dir(app_name: str = "dispoun-scrapper") -> Path:
    """Directorio por defecto para artefactos de ejecución (XDG state)."""
    base = Path(user_state_path(app_name, ensure_exists=True))
    runs = base / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    return runs


def default_config_file(app_name: str = "dispoun-scrapper") -> Path:
    """Ruta por defecto del config (XDG config)."""
    cfg_dir = Path(user_config_path(app_name, ensure_exists=True))
    return cfg_dir / "config.json"
