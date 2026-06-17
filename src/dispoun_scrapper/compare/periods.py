from __future__ import annotations

from dispoun_scrapper.shared.models import PeriodoAcademico

_SUFIJOS_REGULARES = {"10", "30"}


def semestres_atras(periodo_base: PeriodoAcademico, n: int) -> list[str]:
    if n < 1:
        raise ValueError("n debe ser >= 1")

    year = int(periodo_base[:4])
    suffix = periodo_base[4:]
    if suffix not in _SUFIJOS_REGULARES:
        raise ValueError(
            f"Periodo base '{periodo_base}' debe terminar en 10 o 30 (periodo regular)"
        )

    periodos: list[str] = []
    while len(periodos) < n:
        periodos.append(f"{year}{suffix}")
        if suffix == "30":
            suffix = "10"
        else:
            suffix = "30"
            year -= 1
    return periodos
