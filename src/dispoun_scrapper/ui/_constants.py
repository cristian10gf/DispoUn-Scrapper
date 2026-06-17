"""Constantes compartidas de la UI: nombres y orden de días."""

from __future__ import annotations

import pandas as pd

DIAS_NOMBRES = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}

DIAS_ORDER = {d: i for i, d in enumerate(DIAS_NOMBRES)}

# Misma lógica que compare/service.py::es_virtual — mantener sincronizadas.
_SALONES_VIRTUALES = {"NNS", "VIRT"}
_DIAS_VIRTUALES = {"S", "D"}


def es_virtual_df(df: pd.DataFrame) -> pd.Series:
    """Bool Series: True si la fila es virtual según las reglas del CLI."""
    idx = df.index
    mod = (
        df["modalidad"].fillna("").str.lower().str.contains("virtual", regex=False)
        if "modalidad" in df.columns
        else pd.Series(False, index=idx)
    )
    salon = (
        df["nombre_salon"].fillna("").str.strip().str.upper().isin(_SALONES_VIRTUALES)
        if "nombre_salon" in df.columns
        else pd.Series(False, index=idx)
    )
    dia = (
        df["dia"].fillna("").isin(_DIAS_VIRTUALES)
        if "dia" in df.columns
        else pd.Series(False, index=idx)
    )
    return mod | salon | dia


def es_virtual_nrc(nrc_info: dict) -> bool:
    """True si el dict de get_nrc_info corresponde a un NRC virtual."""
    if "virtual" in str(nrc_info.get("modalidad", "")).lower():
        return True
    for h in nrc_info.get("horarios", []):
        if str(h.get("salon", "")).strip().upper() in _SALONES_VIRTUALES:
            return True
        # dia ya está traducido a nombre completo en get_nrc_info
        if h.get("dia", "")[:1].upper() in {"S", "D"}:
            return True
    return False
