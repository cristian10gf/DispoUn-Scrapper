from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..paths import default_runs_dir


@dataclass
class ScrapperConfig:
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
    output_dir: Path = field(default_factory=default_runs_dir)
    datos_periodo: str = "202610"
    datos_nivel: str = "PR"
