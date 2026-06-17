"""Utilidades para conversión de códigos de día del scrapper."""

from __future__ import annotations

from typing import Literal

DiaEspanol = Literal["L", "M", "X", "J", "V", "S", "D"]

DIA_CONVERSION_MAP: dict[str, DiaEspanol] = {
    "M": "L",
    "T": "M",
    "W": "X",
    "R": "J",
    "F": "V",
    "S": "S",
    "U": "D",
}

DIA_COMPUESTO_MAP: dict[str, list[str]] = {
    "MF": ["M", "F"],
    "MW": ["M", "W"],
    "TR": ["T", "R"],
    "TW": ["T", "W"],
    "TF": ["T", "F"],
    "WR": ["W", "R"],
    "WF": ["W", "F"],
    "RF": ["R", "F"],
    "MR": ["M", "R"],
    "MWF": ["M", "W", "F"],
    "TWR": ["T", "W", "R"],
    "MTWRF": ["M", "T", "W", "R", "F"],
    "MTWRFS": ["M", "T", "W", "R", "F", "S"],
    "MTWRFSU": ["M", "T", "W", "R", "F", "S", "U"],
}


DIA_NOMBRE: dict[str, str] = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}


def dia_nombre_completo(dia: str) -> str:
    return DIA_NOMBRE.get(dia.upper(), dia)


def convert_single_dia(dia_code: str) -> DiaEspanol:
    dia_normalized = dia_code.strip().upper()

    if dia_normalized in {"L", "X", "J"}:
        return dia_normalized  # type: ignore

    if dia_normalized in DIA_CONVERSION_MAP:
        return DIA_CONVERSION_MAP[dia_normalized]

    if dia_normalized in {"M", "V", "S", "D"}:
        return dia_normalized  # type: ignore

    raise ValueError(
        f"Código de día inválido: '{dia_code}'. "
        "Debe ser uno de: M, T, W, R, F, S, U (inglés) "
        "o L, M, X, J, V, S, D (español)"
    )


def expand_dia_compuesto(dia_code: str) -> list[DiaEspanol]:
    dia_normalized = dia_code.strip().upper()
    if not dia_normalized:
        raise ValueError("Código de día no puede estar vacío")

    if dia_normalized in DIA_COMPUESTO_MAP:
        dias_ingleses = DIA_COMPUESTO_MAP[dia_normalized]
        return [DIA_CONVERSION_MAP[d] for d in dias_ingleses]

    if len(dia_normalized) == 1:
        return [convert_single_dia(dia_normalized)]

    dias_expandidos: list[DiaEspanol] = []
    for char in dia_normalized:
        dia_convertido = convert_single_dia(char)
        if dia_convertido not in dias_expandidos:
            dias_expandidos.append(dia_convertido)
    return dias_expandidos


def is_dia_compuesto(dia_code: str) -> bool:
    dia_normalized = dia_code.strip().upper()
    return dia_normalized in DIA_COMPUESTO_MAP or len(dia_normalized) > 1
