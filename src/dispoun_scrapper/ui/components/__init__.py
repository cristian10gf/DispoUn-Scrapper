"""Componentes reutilizables de Streamlit."""

from __future__ import annotations

from .displays import (
    display_calendar_view,
    display_dataframe,
    display_grupos_comparison,
    display_heatmap,
    display_horario_profesor,
    display_horario_salon,
    display_metric_cards,
    display_nrc_info,
)
from .inputs import dia_selector, hora_selector, multi_materia_selector, search_input

__all__ = [
    "dia_selector",
    "display_calendar_view",
    "display_dataframe",
    "display_grupos_comparison",
    "display_heatmap",
    "display_horario_profesor",
    "display_horario_salon",
    "display_metric_cards",
    "display_nrc_info",
    "hora_selector",
    "multi_materia_selector",
    "search_input",
]
