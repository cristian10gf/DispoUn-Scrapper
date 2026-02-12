from __future__ import annotations

from .scrapper_v2 import (
    CODIGOS_MATERIAS,
    DEFAULT_NIVEL,
    DEFAULT_PERIODO,
    NIVELES,
    URL_MONITORIAS,
    URL_NRCINFO,
    V2_NRCINFO,
    build_base_params,
    build_codigo_params,
    build_nrc_params,
    dias,
    get_nombre_periodo,
    getmateriasinfo,
    getMonitorias,
    getnrcinfo,
)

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
