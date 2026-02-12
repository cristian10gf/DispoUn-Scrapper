"""DispoUn Scrapper.

Paquete instalable con CLI (`dispoun-scrapper`) y APIs programáticas.
"""

from __future__ import annotations

from .adapters import APIClient, DataTransformer, ScrapperAdapter, ScrapperConfig
from .core import (
    CODIGOS_MATERIAS,
    URL_MONITORIAS,
    URL_NRCINFO,
    V2_NRCINFO,
    dias,
    getmateriasinfo,
    getMonitorias,
    getnrcinfo,
)
from .utils import expand_dia_compuesto

__all__ = [
    "__version__",
    "APIClient",
    "DataTransformer",
    "ScrapperAdapter",
    "ScrapperConfig",
    "CODIGOS_MATERIAS",
    "URL_MONITORIAS",
    "URL_NRCINFO",
    "V2_NRCINFO",
    "dias",
    "getMonitorias",
    "getmateriasinfo",
    "getnrcinfo",
    "expand_dia_compuesto",
]

__version__ = "1.0.0"
