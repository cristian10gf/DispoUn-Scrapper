"""Compat: mantener imports antiguos.

Este módulo existía como implementación monolítica. La implementación se
dividió en módulos pequeños en este paquete.
"""

from __future__ import annotations

from .constants import (
    CODIGOS_MATERIAS,
    DEFAULT_NIVEL,
    DEFAULT_PERIODO,
    NIVELES,
    URL_MONITORIAS,
    URL_NRCINFO,
    V2_NRCINFO,
    dias,
)
from .params import build_base_params, build_codigo_params, build_nrc_params, get_nombre_periodo
from .sara import getMonitorias
from .sia import getmateriasinfo, getnrcinfo

__all__ = [
    "CODIGOS_MATERIAS",
    "DEFAULT_NIVEL",
    "DEFAULT_PERIODO",
    "NIVELES",
    "URL_MONITORIAS",
    "URL_NRCINFO",
    "V2_NRCINFO",
    "build_base_params",
    "build_codigo_params",
    "build_nrc_params",
    "dias",
    "get_nombre_periodo",
    "getMonitorias",
    "getmateriasinfo",
    "getnrcinfo",
]
