from __future__ import annotations

from pydantic import BaseModel


class VirtualClase(BaseModel):
    nrc: int
    codigo_materia: str
    nombre_materia: str
    profesor: str
    dia: str
    modalidad: str
    nombre_salon: str


class NrcVirtual(BaseModel):
    nrc: int
    codigo_materia: str
    profesor: str
    dia: str
    modalidad: str
    nombre_salon: str


class TendenciaPeriodo(BaseModel):
    periodo: str
    dias: list[str]
    modalidad: str
    profesores: list[str]
    error: str | None = None
