from __future__ import annotations

from datetime import date, time

import pytest

from dispoun_scrapper.adapters.transformer import DataTransformer


def test_parse_time_accepts_hhmm_and_hh_colon_mm() -> None:
    assert DataTransformer.parse_time("0630") == time(6, 30)
    assert DataTransformer.parse_time("6:30") == time(6, 30)
    assert DataTransformer.parse_time("06:30") == time(6, 30)


def test_parse_date_accepts_multiple_formats() -> None:
    assert DataTransformer.parse_date("15-JAN-25") == date(2025, 1, 15)
    assert DataTransformer.parse_date("2025-01-15") == date(2025, 1, 15)
    assert DataTransformer.parse_date("15/01/2025") == date(2025, 1, 15)


@pytest.mark.parametrize(
    ("lugar", "expected"),
    [
        ("POR ASIGNAR", ("Por asignar", "Por asignar")),
        ("BKCP-101", ("Bloque Biblioteca", "101")),
        ("A-101", ("Bloque A", "101")),
    ],
)
def test_parse_lugar_basic_cases(lugar: str, expected: tuple[str, str]) -> None:
    assert DataTransformer.parse_lugar(lugar) == expected


def test_convert_dia_code_compuesto() -> None:
    assert DataTransformer.convert_dia_code("TWR") == ["M", "X", "J"]
    assert DataTransformer.convert_dia_code("MWF") == ["L", "X", "V"]


def test_transform_materia_horarios_expands_days() -> None:
    materia = {
        "nrc": "12345",
        "nombre": "Materia",
        "codigo": "IST 1234",
        "grupo": "1",
        "nivel": "PR",
        "modalidad": "Presencial",
        "cupos": "10",
        "matriculados": "3",
        "departamento": "Dept",
        "horarios": [
            {
                "fecha_inicio": "15-JAN-25",
                "fecha_fin": "30-JUN-25",
                "dia": "MWF",
                "hora": "06:30 - 08:00",
                "lugar": "A-101",
                "profesor": "Profe",
            }
        ],
    }

    horarios = DataTransformer.transform_materia_horarios(materia)
    assert len(horarios) == 3
    assert {h["dia"] for h in horarios} == {"L", "X", "V"}
    assert all(h["hora_inicio"] == time(6, 30) for h in horarios)
    assert all(h["hora_fin"] == time(8, 0) for h in horarios)


def test_transform_materia_horarios_skips_invalid_day_code() -> None:
    materia = {
        "nrc": "12345",
        "nombre": "Materia",
        "codigo": "IST 1234",
        "horarios": [
            {
                "fecha_inicio": "2025-01-15",
                "fecha_fin": "2025-06-30",
                "dia": "???",
                "hora": "06:30 - 08:00",
                "lugar": "A-101",
                "profesor": "Profe",
            }
        ],
    }

    assert DataTransformer.transform_materia_horarios(materia) == []
