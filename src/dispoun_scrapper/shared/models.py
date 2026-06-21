from __future__ import annotations

from datetime import date, time
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from .dia_converter import DiaEspanol

NivelAcademico = Literal["PR", "PG", "EC"]

# ponytail: agregar valor si SIA introduce modalidades nuevas.
Modalidad = Literal[
    "Bimodal (Hyflex)",
    "Estrato 0",
    "Hibrida",
    "Laboratorio",
    "Practica de Campo",
    "Presencial",
    "Semipresencial (Blended)",
    "Teoria",
    "Virtual",
]

PeriodoAcademico = Annotated[str, Field(pattern=r"^\d{4}(10|20|30)$")]

CodigoConjunto = Annotated[str, Field(pattern=r"^[A-Z]{2,4}$")]

CodigoMateria = Annotated[str, Field(pattern=r"^[A-Z]{2,4}[\s\-]?\d+$")]


class RunStats(BaseModel):
    total_nrcs_scrapeados: int = 0
    total_horarios_generados: int = 0
    total_enviados: int = 0
    total_errores: int = 0
    horarios_file: str | None = None
    datos_periodo: str = ""
    datos_nivel: str = ""
    inicio: str = ""
    fin: str | None = None


class HorarioMateria(BaseModel):
    codigo_conjunto: CodigoConjunto
    id_materia: int
    nombre_materia: str
    departamento: str
    nivel: NivelAcademico
    nrc: int
    grupo: int
    matriculados: int
    cupos: int
    modalidad: Modalidad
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
