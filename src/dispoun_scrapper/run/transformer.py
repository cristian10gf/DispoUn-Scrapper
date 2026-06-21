from __future__ import annotations

import logging
from datetime import date
from datetime import time as time_type
from typing import Any

from ..core.constants import DEFAULT_PERIODO
from ..shared import DiaEspanol, expand_dia_compuesto
from ..shared.models import HorarioMateria, HorarioSimple

logger = logging.getLogger(__name__)


class DataTransformer:
    @staticmethod
    def parse_time(time_str: str) -> time_type:
        time_str = time_str.strip()

        if ":" in time_str:
            parts = time_str.split(":")
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) > 1 else 0
        else:
            time_str = time_str.zfill(4)
            hour = int(time_str[:2])
            minute = int(time_str[2:4])

        return time_type(hour=hour, minute=minute, second=0)

    @staticmethod
    def parse_date(date_str: str) -> date:
        date_str = date_str.strip()

        if "-" in date_str and len(date_str.split("-")) == 3:
            parts = date_str.split("-")

            if len(parts[0]) == 2 and len(parts[2]) == 2:
                day = int(parts[0])
                month_str = parts[1].upper()
                year = int(f"20{parts[2]}")

                month_map = {
                    "JAN": 1,
                    "FEB": 2,
                    "MAR": 3,
                    "APR": 4,
                    "MAY": 5,
                    "JUN": 6,
                    "JUL": 7,
                    "AUG": 8,
                    "SEP": 9,
                    "OCT": 10,
                    "NOV": 11,
                    "DEC": 12,
                }

                month = month_map.get(month_str, 1)
                return date(year=year, month=month, day=day)

            if len(parts[0]) == 4:
                return date(year=int(parts[0]), month=int(parts[1]), day=int(parts[2]))

        if "/" in date_str:
            parts = date_str.split("/")
            if len(parts) == 3:
                return date(year=int(parts[2]), month=int(parts[1]), day=int(parts[0]))

        try:
            return date.fromisoformat(date_str)
        except ValueError:
            logger.warning(f"No se pudo parsear fecha '{date_str}', usando fecha actual")
            return date.today()

    @staticmethod
    def parse_lugar(lugar: str) -> tuple[str, str]:
        lugar = lugar.strip()
        if not lugar or lugar == "POR ASIGNAR":
            return ("Por asignar", "Por asignar")

        lugar_clean = lugar.replace(" ", "")
        partes = lugar_clean.split("-")
        primer_segmento = partes[0]

        if primer_segmento == "BKCP":
            bloque = "Bloque Biblioteca"
            salon = "-".join(partes[1:]) if len(partes) > 1 else primer_segmento
            return (bloque, salon)

        codigo_bloque: str | None = None

        if len(primer_segmento) == 2:
            codigo_bloque = primer_segmento[0]
        elif len(primer_segmento) == 3:
            codigo_bloque = primer_segmento[1]
        elif len(primer_segmento) >= 4:
            char_pos_4 = primer_segmento[4] if len(primer_segmento) > 4 else None
            if char_pos_4 and char_pos_4.isdigit() and char_pos_4 in "1234":
                codigo_bloque = "I"
            elif char_pos_4 and char_pos_4.isalpha():
                codigo_bloque = char_pos_4
            else:
                for char in primer_segmento:
                    if char.isalpha():
                        codigo_bloque = char
                        break
        elif primer_segmento.isalpha():
            codigo_bloque = primer_segmento

        bloque = f"Bloque {codigo_bloque}" if codigo_bloque else "Bloque Sin Especificar"

        if len(partes) >= 3:
            salon = "-".join(partes[1:])
        elif len(partes) == 2:
            salon = partes[1]
        else:
            salon = lugar_clean

        return (bloque, salon)

    @staticmethod
    def _dates_from_periodo(periodo: str) -> tuple[date, date]:
        year = int(periodo[:4])
        if periodo.endswith("30"):
            return date(year, 7, 15), date(year, 11, 30)
        return date(year, 1, 15), date(year, 6, 30)  # semestre 10 o 20

    @staticmethod
    def convert_dia_code(dia_code: str) -> list[DiaEspanol]:
        try:
            return expand_dia_compuesto(dia_code)
        except ValueError as e:
            level = logger.debug if not dia_code.strip() else logger.warning
            level(f"Error convirtiendo código de día '{dia_code}': {e}")
            return []

    @staticmethod
    def transform_materia_horarios(materia_data: dict[str, Any]) -> list[HorarioMateria]:
        horarios_api: list[HorarioMateria] = []

        nrc = int(materia_data.get("nrc", "") or 0)
        nombre = materia_data.get("nombre", "")
        codigo = materia_data.get("codigo", "")
        grupo = int(materia_data.get("grupo", "1") or 1)
        nivel = materia_data.get("nivel", "PR")
        modalidad = materia_data.get("modalidad", "Presencial")
        cupos_str = str(materia_data.get("cupos", "0"))
        matriculados_str = str(materia_data.get("matriculados", "0"))
        departamento = materia_data.get("departamento", "Sin Departamento")

        codigo_conjunto = ""
        id_materia = 0
        if codigo and " " in codigo:
            parts = codigo.split(" ")
            codigo_conjunto = parts[0]
            try:
                id_materia = int(parts[1])
            except (ValueError, IndexError):
                id_materia = 0

        cupos = int(cupos_str) if cupos_str.isdigit() else 0
        matriculados = int(matriculados_str) if matriculados_str.isdigit() else 0

        for horario in materia_data.get("horarios", []):
            try:
                fecha_inicio = horario.get("fecha_inicio", "")
                fecha_fin = horario.get("fecha_fin", "")
                dia_raw = horario.get("dia", "")
                hora_raw = horario.get("hora", "")
                lugar = horario.get("lugar", "")
                profesor = horario.get("profesor", "N/A")

                fecha_inicio_fmt = DataTransformer.parse_date(fecha_inicio)
                fecha_fin_fmt = DataTransformer.parse_date(fecha_fin)

                dias_expandidos = DataTransformer.convert_dia_code(dia_raw)
                if not dias_expandidos:
                    continue

                if " - " in hora_raw:
                    hora_inicio_raw, hora_fin_raw = hora_raw.split(" - ")
                    hora_inicio = DataTransformer.parse_time(hora_inicio_raw.strip())
                    hora_fin = DataTransformer.parse_time(hora_fin_raw.strip())
                else:
                    continue

                nombre_bloque, nombre_salon = DataTransformer.parse_lugar(lugar)

                piso = None
                if nombre_salon and len(nombre_salon) >= 2 and nombre_salon[0].isalpha() and nombre_salon[1].isdigit():
                    try:
                        piso = int(nombre_salon[1])
                    except ValueError:
                        piso = None

                for dia_fmt in dias_expandidos:
                    horarios_api.append(
                        HorarioMateria(
                            codigo_conjunto=codigo_conjunto,
                            id_materia=id_materia,
                            nombre_materia=nombre,
                            departamento=departamento,
                            nivel=nivel,
                            nrc=nrc,
                            grupo=grupo,
                            matriculados=matriculados,
                            cupos=cupos,
                            modalidad=modalidad,
                            nombre_bloque=nombre_bloque,
                            nombre_salon=nombre_salon,
                            piso=piso,
                            profesor=profesor,
                            dia=dia_fmt,
                            hora_inicio=hora_inicio,
                            hora_fin=hora_fin,
                            fecha_inicio=fecha_inicio_fmt,
                            fecha_fin=fecha_fin_fmt,
                            active=True,
                        )
                    )

            except Exception as e:
                logger.error(f"Error transformando horario de NRC {nrc}: {e}")
                continue

        return horarios_api

    @staticmethod
    def transform_nrc_horario(
        nrc_data: dict[str, Any],
        fecha_inicio: date | None = None,
        fecha_fin: date | None = None,
        datos_periodo: str = DEFAULT_PERIODO,
    ) -> list[HorarioSimple]:
        from ..core import dias as dias_en

        horarios: list[HorarioSimple] = []

        if fecha_inicio is None or fecha_fin is None:
            fi, ff = DataTransformer._dates_from_periodo(datos_periodo)
            fecha_inicio = fecha_inicio or fi
            fecha_fin = fecha_fin or ff

        nrc = nrc_data.get("nrc")
        teachers = nrc_data.get("teachers", [])
        blocks = nrc_data.get("blocks", [])

        profesor_principal = teachers[0] if teachers else "N/A"

        for block in blocks:
            if len(block) < 3:
                continue

            dia_code = block[0]
            if dia_code not in dias_en:
                continue

            hora_range = str(block[1]).replace(" ", "")
            if "-" not in hora_range:
                continue

            try:
                hora_inicio_str, hora_fin_str = hora_range.split("-")
                hora_inicio = DataTransformer.parse_time(hora_inicio_str)
                hora_fin = DataTransformer.parse_time(hora_fin_str)
            except Exception:
                continue

            bloque_salon = str(block[2]).replace(" ", "").split("-")
            salon = bloque_salon[-1] if bloque_salon else "N/A"

            dias_expandidos = DataTransformer.convert_dia_code(dia_code)
            if not dias_expandidos:
                continue

            for dia_api in dias_expandidos:
                horarios.append(
                    HorarioSimple(
                        profesor=profesor_principal,
                        nrc=str(nrc) if nrc is not None else "",
                        salon=salon,
                        dia=dia_api,
                        hora_inicio=hora_inicio,
                        hora_fin=hora_fin,
                        fecha_inicio=fecha_inicio,
                        fecha_fin=fecha_fin,
                        active=True,
                    )
                )

        return horarios

    @staticmethod
    def transform_monitoria(monitoria_data: dict[str, Any], datos_periodo: str = DEFAULT_PERIODO) -> list[HorarioSimple]:
        horarios: list[HorarioSimple] = []
        persona_apoyo = monitoria_data.get("Persona_Apoyo", "N/A")
        horarios_raw = monitoria_data.get("Horario", [])

        for horario_item in horarios_raw:
            try:
                dia_es = horario_item.get("dia", "")
                hora_raw = horario_item.get("hora", "")
                lugar = horario_item.get("lugar", "N/A")
                _fi, _ff = DataTransformer._dates_from_periodo(datos_periodo)
                fecha_inicio = horario_item.get("fecha_inicio") or _fi.isoformat()
                fecha_fin = horario_item.get("fecha_fin") or _ff.isoformat()

                if " - " not in hora_raw:
                    continue
                hora_inicio_str, hora_fin_str = hora_raw.split(" - ")

                dia_api = dia_es

                horarios.append(
                    HorarioSimple(
                        profesor=persona_apoyo,
                        nrc=f"MON-{monitoria_data.get('ID', 'UNKNOWN')}",
                        salon=lugar,
                        dia=dia_api,
                        hora_inicio=DataTransformer.parse_time(hora_inicio_str),
                        hora_fin=DataTransformer.parse_time(hora_fin_str),
                        fecha_inicio=DataTransformer.parse_date(str(fecha_inicio)),
                        fecha_fin=DataTransformer.parse_date(str(fecha_fin)),
                        active=True,
                    )
                )
            except Exception as e:
                logger.warning(f"Error transformando horario de monitoría: {e}")
                continue

        return horarios
