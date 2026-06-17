from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

import httpx
from bs4 import BeautifulSoup, Tag

from .constants import DEFAULT_NIVEL, DEFAULT_PERIODO, URL_ORIGIN
from .params import build_codigo_params, build_nrc_params

if TYPE_CHECKING:
    from ..shared.models import NivelAcademico, PeriodoAcademico

def getnrcinfo(
    code: str,
    url_nrcinfo: str,
    datos_periodo: PeriodoAcademico = DEFAULT_PERIODO,
    datos_nivel: NivelAcademico = DEFAULT_NIVEL,
    *,
    timeout: float = 30.0,
) -> dict[str, Any]:
    request_params = build_nrc_params(datos_periodo, datos_nivel)
    request_params["nrc"] = code

    response = httpx.post(
        url_nrcinfo,
        data=request_params,
        headers={"Origin": URL_ORIGIN},
        timeout=timeout,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")
    nrcdiv: Tag = soup.find("div")  # type: ignore

    all_p = nrcdiv.find_all("p")
    name = all_p[0].get_text()
    nrc = all_p[2].get_text(separator="|").split("|")[5].strip()
    p4_parts = all_p[4].get_text(separator="|").split("|")
    matriculados = p4_parts[1].strip() if len(p4_parts) > 1 else ""
    quotas = p4_parts[3].strip() if len(p4_parts) > 3 else ""
    classcode = all_p[2].get_text(separator="|").split("|")[1].strip()

    blocks: list[list[str]] = []
    table_colums = nrcdiv.find("table").find_all("tr")  # type: ignore
    for colum in table_colums[1:]:
        block = [td.get_text(strip=True) for td in colum.find_all("td")]
        blocks.append(block[2:])

    text = all_p[5].get_text()
    text = text.replace("Profesor(es):", "").strip()
    text = re.sub(r"([a-z])([A-Z])", r"\1-\2", text)
    teachers = text.split("-")

    return {
        "name": name,
        "nrc": nrc,
        "teachers": teachers,
        "blocks": blocks,
        "quotas": quotas,
        "matriculados": matriculados,
        "classcode": classcode,
    }


def getmateriasinfo(
    code: str,
    url_nrcinfo: str,
    datos_periodo: PeriodoAcademico = DEFAULT_PERIODO,
    datos_nivel: NivelAcademico = DEFAULT_NIVEL,
    *,
    timeout: float = 30.0,
) -> list[dict[str, Any]]:
    request_params = build_codigo_params(datos_periodo, datos_nivel)
    request_params["mat"] = code

    response = httpx.post(
        url_nrcinfo,
        data=request_params,
        headers={"Origin": URL_ORIGIN},
        timeout=timeout,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")
    materias_divs = soup.find_all("div", class_="div")

    materias: list[dict[str, Any]] = []
    for div in materias_divs:
        materia: dict[str, Any] = {}

        nombre = div.find("p", class_="msg1")
        materia["nombre"] = nombre.get_text(strip=True) if nombre else ""

        depto = div.find("p", string=lambda x: x and "Departamento:" in x)  # type: ignore
        if not depto:
            depto = div.find_all("p")[1]
        materia["departamento"] = (
            depto.get_text(strip=True).replace("Departamento:", "").strip()  # type: ignore
        )

        p_info = div.find_all("p")[2].get_text(separator=" ", strip=True)
        partes = re.findall(
            r"(Materia:\s+\w+\s+\d+|Grupo:\s+\d+|NRC:\s+\d+|Nivel:\s+\w+)",
            p_info,
        )
        for part in partes:
            if "Materia:" in part:
                materia["codigo"] = part.replace("Materia:", "").strip()
            if "Grupo:" in part:
                materia["grupo"] = part.replace("Grupo:", "").strip()
            if "NRC:" in part:
                materia["nrc"] = part.replace("NRC:", "").strip()
            if "Nivel:" in part:
                materia["nivel"] = part.replace("Nivel:", "").strip()

        modalidad = div.find("p").find_next("u")  # type: ignore
        materia["modalidad"] = (
            modalidad.get_text(strip=True).replace("Modalidad:", "").strip() if modalidad else ""
        )

        p_cupos = div.find_all("p")[4].get_text(separator=" ", strip=True)
        if "Matriculados:" in p_cupos and "Cupos Disponibles Totales:" in p_cupos:
            parts = p_cupos.replace("\n", "").split("Cupos Disponibles Totales:")
            materia["matriculados"] = parts[0].replace("Matriculados:", "").strip()
            materia["cupos"] = parts[1].strip()

        horarios: list[dict[str, str]] = []
        tabla = div.find("table")
        if tabla:
            filas = tabla.find_all("tr")[1:]
            for fila in filas:
                columnas = fila.find_all("td")
                if len(columnas) == 6:
                    horarios.append(
                        {
                            "fecha_inicio": columnas[0].text.strip(),
                            "fecha_fin": columnas[1].text.strip(),
                            "dia": columnas[2].text.strip(),
                            "hora": columnas[3].text.strip(),
                            "lugar": columnas[4].text.strip(),
                            "profesor": columnas[5].text.strip(),
                        }
                    )

        materia["horarios"] = horarios
        materias.append(materia)

    return materias
