from __future__ import annotations

from typing import Any

import typer
from pydantic import TypeAdapter, ValidationError

from .models import CodigoConjunto, CodigoMateria, PeriodoAcademico

_periodo_adapter: TypeAdapter[PeriodoAcademico] = TypeAdapter(PeriodoAcademico)
_codigo_conjunto_adapter: TypeAdapter[CodigoConjunto] = TypeAdapter(CodigoConjunto)
_codigo_materia_adapter: TypeAdapter[CodigoMateria] = TypeAdapter(CodigoMateria)


def _typer_validate(adapter: TypeAdapter[Any], value: str, msg: str) -> str:
    try:
        return adapter.validate_python(value)
    except ValidationError as e:
        raise typer.BadParameter(msg) from e


def validate_periodo(value: str) -> str:
    return _typer_validate(_periodo_adapter, value, f"Formato esperado AAAA10/20/30, recibido: '{value}'")


def validate_codigo_conjunto(value: str) -> str:
    return _typer_validate(_codigo_conjunto_adapter, value.upper(), f"Código de grupo inválido: '{value}'. Ejemplo: IST, ADM, MAT")


def validate_codigo_materia(value: str) -> str:
    return _typer_validate(_codigo_materia_adapter, value.upper(), f"Código de materia inválido: '{value}'. Ejemplo: ADM11003, IST 1234")
