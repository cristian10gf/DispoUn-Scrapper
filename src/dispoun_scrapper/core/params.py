from __future__ import annotations

from .constants import NIVELES


def get_nombre_periodo(datos_periodo: str) -> str:
    year = datos_periodo[:4]
    semestre_code = datos_periodo[4:]

    semestres = {
        "10": "Primer Semestre",
        "30": "Segundo Semestre",
        "20": "Intersemestral",
    }
    semestre_nombre = semestres.get(semestre_code, f"Periodo {semestre_code}")
    return f"{semestre_nombre} {year}"


def build_base_params(datos_periodo: str, datos_nivel: str) -> dict[str, str]:
    return {
        "valida": "OK",
        "datos_periodo": datos_periodo,
        "nom_periodo": get_nombre_periodo(datos_periodo),
        "datos_nivel": datos_nivel,
        "nom_nivel": NIVELES.get(datos_nivel, datos_nivel),
    }


def build_nrc_params(datos_periodo: str, datos_nivel: str) -> dict[str, str]:
    return {"BtnNRC": "Buscar", **build_base_params(datos_periodo, datos_nivel)}


def build_codigo_params(datos_periodo: str, datos_nivel: str) -> dict[str, str]:
    return {"BtnCodigo": "Buscar", **build_base_params(datos_periodo, datos_nivel)}
