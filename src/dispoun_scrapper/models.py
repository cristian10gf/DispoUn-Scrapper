from __future__ import annotations

from datetime import date, time

from pydantic import BaseModel

from .utils import DiaEspanol


class HorarioMateria(BaseModel):
    codigo_conjunto: str
    id_materia: int
    nombre_materia: str
    departamento: str
    nivel: str
    nrc: int
    grupo: int
    matriculados: int
    cupos: int
    modalidad: str
    nombre_bloque: str
    nombre_salon: str
    piso: int | None
    profesor: str
    dia: DiaEspanol
    hora_inicio: time
    hora_fin: time
    fecha_inicio: date
    fecha_fin: date
    active: bool


class HorarioSimple(BaseModel):
    profesor: str
    nrc: str
    salon: str
    dia: DiaEspanol
    hora_inicio: time
    hora_fin: time
    fecha_inicio: date
    fecha_fin: date
    active: bool
