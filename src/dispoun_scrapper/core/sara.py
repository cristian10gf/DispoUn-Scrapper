from __future__ import annotations

import html
import re
from datetime import datetime
from typing import Any

import httpx
from bs4 import BeautifulSoup

meses_map = {
    "Ene": "JAN",
    "Feb": "FEB",
    "Mar": "MAR",
    "Abr": "APR",
    "May": "MAY",
    "Jun": "JUN",
    "Jul": "JUL",
    "Ago": "AUG",
    "Sep": "SEP",
    "Oct": "OCT",
    "Nov": "NOV",
    "Dic": "DEC",
}

# Nota: el scrapper de monitorías ya retorna días en español (L/M/X/...) en algunos casos.
dia_map = {
    "Lun": "L",
    "Mar": "M",
    "Mie": "X",
    "Jue": "J",
    "Vie": "V",
    "Sab": "S",
    "Dom": "D",
}

horario_regex = re.compile(r"(\w{3})\s+([\d:]{3,5}[ap]m)\s+-\s+([\d:]{3,5}[ap]m)\s+(.*)")


def format_fecha(date_str: str) -> str:
    try:
        parts = date_str.split("/")
        if len(parts) != 3:
            return date_str
        dia = parts[0].zfill(2)
        mes_es = parts[1].capitalize()
        mes_en = meses_map.get(mes_es, mes_es.upper())
        ano = parts[2]
        return f"{dia}-{mes_en}-{ano}"
    except Exception:
        return date_str


def format_hora(time_str: str) -> str:
    try:
        time_obj = datetime.strptime(time_str.upper(), "%I:%M%p")
        return time_obj.strftime("%H%M")
    except Exception:
        return time_str


def parse_horario(raw_html: str | None) -> list[dict[str, str]]:
    if not raw_html or not isinstance(raw_html, str):
        return []

    soup = BeautifulSoup(raw_html, "html.parser")
    text = soup.get_text(separator="\n", strip=True)
    clean_text = html.unescape(text)

    horarios_list: list[dict[str, str]] = []
    current_fecha_inicio: str | None = None
    current_fecha_fin: str | None = None

    lines = clean_text.split("\n")
    for line in lines:
        if not line.strip():
            continue

        if " a " in line and line.endswith(":"):
            try:
                date_range_str = line.strip(":")
                inicio_str, fin_str = date_range_str.split(" a ")
                current_fecha_inicio = format_fecha(inicio_str.strip())
                current_fecha_fin = format_fecha(fin_str.strip())
            except Exception:
                current_fecha_inicio = None
                current_fecha_fin = None

        elif line.startswith("•") and current_fecha_inicio:
            line_content = line.strip("• ")
            match = horario_regex.search(line_content)
            if not match:
                continue
            try:
                dia_raw = match.group(1).capitalize()
                hora_inicio_raw = match.group(2)
                hora_fin_raw = match.group(3)
                lugar = match.group(4).strip()

                dia = dia_map.get(dia_raw, dia_raw)
                hora_inicio = format_hora(hora_inicio_raw)
                hora_fin = format_hora(hora_fin_raw)

                horarios_list.append(
                    {
                        "fecha_inicio": current_fecha_inicio,
                        "fecha_fin": current_fecha_fin or current_fecha_inicio,
                        "dia": dia,
                        "hora": f"{hora_inicio} - {hora_fin}",
                        "lugar": lugar,
                    }
                )
            except Exception:
                continue

    return horarios_list


_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "es-CO,es;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Referer": "https://sara.uninorte.edu.co/portal2/",
    "Origin": "https://sara.uninorte.edu.co",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
}


def getMonitorias(url_monitorias: str, *, timeout: float = 30.0) -> list[dict[str, Any]]:
    response = httpx.get(url_monitorias, timeout=timeout, headers=_HEADERS, follow_redirects=False)
    if response.status_code in (301, 302, 303, 307, 308):
        raise RuntimeError(
            f"SARA bloqueó la solicitud ({response.status_code}). "
            "El endpoint está protegido por bot detection (Radware). Intenta de nuevo más tarde."
        )
    response.raise_for_status()
    try:
        data = response.json()
    except Exception as exc:
        raise RuntimeError("SARA no devolvió JSON válido. Puede estar bloqueado por bot detection.") from exc

    processed_data: list[dict[str, Any]] = []
    for item in data.get("Grupos", []):
        shared_info: dict[str, Any] = {
            "ID": item.get("ID_Grupo"),
            "Servicio": item.get("Servicio"),
            "Nombre_Grupo": item.get("Nombre_Grupo"),
            "Horario": parse_horario(item.get("Horario_Servicio")),
            "Persona_Apoyo": item.get("Personas_Apoyo") or "N/A",
            "Profesores": item.get("Nombre_Profesores") or "N/A",
        }

        asignaturas_str = item.get("Nombre_Asignatura") or ""
        materias_str = item.get("Materia_Curso") or ""

        if "," in asignaturas_str and "," in materias_str:
            shared_info["Asignaturas"] = [name.strip() for name in asignaturas_str.split(",")]
            shared_info["Materias"] = [code.strip() for code in materias_str.split(",")]
            processed_data.append(shared_info)
        else:
            new_item = shared_info.copy()
            new_item["Asignaturas"] = [asignaturas_str]
            new_item["Materias"] = [materias_str]
            processed_data.append(new_item)

    return processed_data
