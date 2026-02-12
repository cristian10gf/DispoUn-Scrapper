"""Componentes de entrada y selección."""

from __future__ import annotations

from datetime import time

import streamlit as st

DIAS = {
    "L": "Lunes",
    "M": "Martes",
    "X": "Miércoles",
    "J": "Jueves",
    "V": "Viernes",
    "S": "Sábado",
    "D": "Domingo",
}


def search_input(label: str = "Buscar", placeholder: str = "Escribe para buscar...", key: str | None = None) -> str:
    return st.text_input(label, placeholder=placeholder, key=key or f"search_{label}")


def dia_selector(label: str = "Día de la semana", include_all: bool = True, key: str | None = None) -> str | None:
    options = list(DIAS.keys())
    labels = list(DIAS.values())
    if include_all:
        options = [None, *options]  # type: ignore
        labels = ["Todos los días", *labels]
    selected_label = st.selectbox(label, labels, key=key or f"dia_{label}")
    if selected_label == "Todos los días":
        return None
    idx = labels.index(selected_label)
    return options[idx]


def hora_selector(
    label: str = "Hora",
    default_hour: int = 6,
    default_minute: int = 30,
    key: str | None = None,
) -> time:
    col1, col2 = st.columns(2)
    with col1:
        hora = st.number_input(
            f"{label} - Hora",
            min_value=0,
            max_value=23,
            value=default_hour,
            key=f"{key}_h" if key else None,
        )
    with col2:
        minuto = st.selectbox(
            f"{label} - Minuto",
            options=[0, 15, 30, 45],
            index=[0, 15, 30, 45].index(default_minute) if default_minute in [0, 15, 30, 45] else 0,
            key=f"{key}_m" if key else None,
        )
    return time(int(hora), int(minuto))


def multi_materia_selector(
    materias_disponibles: list[str],
    label: str = "Selecciona materias",
    max_selections: int = 5,
    key: str | None = None,
) -> list[str]:
    return st.multiselect(
        label,
        options=materias_disponibles,
        max_selections=max_selections,
        key=key or "multi_materia",
    )


def bloque_selector(
    bloques_disponibles: list[str],
    label: str = "Bloque",
    include_all: bool = True,
    key: str | None = None,
) -> str | None:
    options = ["Todos los bloques", *bloques_disponibles] if include_all else bloques_disponibles
    selected = st.selectbox(label, options, key=key or "bloque_selector")
    return None if selected == "Todos los bloques" else selected


def nrc_input(label: str = "NRC", key: str | None = None) -> int | None:
    value = st.number_input(
        label,
        min_value=0,
        max_value=99999,
        value=0,
        step=1,
        key=key or "nrc_input",
    )
    return int(value) if value > 0 else None
