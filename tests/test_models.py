from __future__ import annotations

from datetime import date, time

import pytest
from pydantic import ValidationError

from dispoun_scrapper.shared.models import HorarioMateria, HorarioSimple


def _horario_materia_kwargs(**overrides):
    base = dict(
        codigo_conjunto="IST",
        id_materia=1234,
        nombre_materia="Programacion",
        departamento="Sistemas",
        nivel="PR",
        nrc=12345,
        grupo=1,
        matriculados=3,
        cupos=10,
        modalidad="Presencial",
        nombre_bloque="Bloque A",
        nombre_salon="101",
        piso=1,
        profesor="Profe",
        dia="L",
        hora_inicio=time(6, 30),
        hora_fin=time(8, 0),
        fecha_inicio=date(2025, 1, 15),
        fecha_fin=date(2025, 6, 30),
        active=True,
    )
    base.update(overrides)
    return base


def test_horario_materia_accepts_valid_data() -> None:
    horario = HorarioMateria(**_horario_materia_kwargs())
    assert horario.nrc == 12345
    assert horario.dia == "L"
    assert horario.piso == 1


def test_horario_materia_allows_piso_none() -> None:
    horario = HorarioMateria(**_horario_materia_kwargs(piso=None))
    assert horario.piso is None


def test_horario_materia_rejects_invalid_dia() -> None:
    with pytest.raises(ValidationError):
        HorarioMateria(**_horario_materia_kwargs(dia="Z"))


def test_horario_materia_dump_preserves_keys() -> None:
    horario = HorarioMateria(**_horario_materia_kwargs())
    dumped = horario.model_dump(mode="json")
    assert dumped["nombre_salon"] == "101"
    assert dumped["hora_inicio"] == "06:30:00"
    assert dumped["fecha_inicio"] == "2025-01-15"


def test_horario_simple_accepts_valid_data() -> None:
    horario = HorarioSimple(
        profesor="Profe",
        nrc="12345",
        salon="101",
        dia="L",
        hora_inicio=time(6, 30),
        hora_fin=time(8, 0),
        fecha_inicio=date(2025, 1, 15),
        fecha_fin=date(2025, 6, 30),
        active=True,
    )
    assert horario.nrc == "12345"
    assert horario.salon == "101"
