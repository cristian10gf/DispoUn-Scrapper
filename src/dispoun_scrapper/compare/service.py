from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from rich import print as _rprint

from ..core import V2_NRCINFO, getmateriasinfo
from ..infra.paths import default_runs_dir
from ..run.transformer import DataTransformer
from ..shared.models import HorarioMateria, NivelAcademico, PeriodoAcademico
from .models import NrcVirtual, TendenciaPeriodo, VirtualClase
from .periods import semestres_atras

_CODIGO_RE = re.compile(r"^([A-Za-z]+)[\s-]*([0-9]+)$")


def parse_codigo_materia(codigo: str) -> tuple[str, int]:
    match = _CODIGO_RE.match(codigo.strip())
    if not match:
        raise ValueError(
            f"Código de materia inválido: '{codigo}'. Formato esperado: letras seguidas de "
            "dígitos, ej. 'ADM11003' o 'IST 1234'."
        )
    grupo, id_str = match.groups()
    return grupo.upper(), int(id_str)


def es_virtual(h: HorarioMateria) -> bool:
    # ponytail: heurística por señales observadas, no por enum cerrado de SIA.
    # Subir de nivel si aparecen falsos positivos (ej. clases presenciales en sábado).
    return (
        "virtual" in h.modalidad.lower()
        or h.nombre_salon.strip().upper() in {"NNS", "VIRT"}
        or h.dia in {"S", "D"}
    )


def _find_cached_horarios_path(
    periodo: PeriodoAcademico, nivel: NivelAcademico, max_age_hours: float
) -> tuple[Path, float] | None:
    runs_dir = default_runs_dir()
    candidates: list[tuple[datetime, Path, float]] = []

    for stats_path in runs_dir.glob("*/stats_*.json"):
        try:
            stats = json.loads(stats_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue

        if stats.get("datos_periodo") != periodo or stats.get("datos_nivel") != nivel:
            continue

        horarios_file = stats.get("horarios_file")
        if not horarios_file:
            continue

        fin_raw = stats.get("fin") or stats.get("inicio")
        if not fin_raw:
            continue
        try:
            fin = datetime.fromisoformat(fin_raw)
        except ValueError:
            continue

        age_hours = (datetime.now() - fin).total_seconds() / 3600
        if age_hours > max_age_hours:
            continue

        horarios_path = Path(horarios_file)
        if horarios_path.exists():
            candidates.append((fin, horarios_path, age_hours))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def _load_horarios_materia(path: Path) -> list[HorarioMateria]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    horarios: list[HorarioMateria] = []
    for record in raw:
        try:
            horarios.append(HorarioMateria.model_validate(record))
        except Exception:
            continue
    return horarios


def get_horarios_grupo(
    grupo: str,
    periodo: str,
    nivel: str,
    *,
    max_age_hours: float = 24.0,
    force_scrape: bool = False,
) -> list[HorarioMateria]:
    if not force_scrape:
        cached = _find_cached_horarios_path(periodo, nivel, max_age_hours)
        if cached is not None:
            cached_path, age_hours = cached
            horarios_cache = _load_horarios_materia(cached_path)
            horarios_grupo = [
                h for h in horarios_cache if h.codigo_conjunto.upper() == grupo.upper()
            ]
            if horarios_grupo:
                _rprint(f"[dim]cache[/dim] horarios {grupo} {periodo} de hace {age_hours:.1f}h")
                return horarios_grupo

    _rprint(f"[dim]scrape[/dim] consultando SIA ({grupo} {periodo})...")
    materias_data = getmateriasinfo(grupo, V2_NRCINFO, datos_periodo=periodo, datos_nivel=nivel)
    horarios: list[HorarioMateria] = []
    for materia in materias_data or []:
        horarios.extend(DataTransformer.transform_materia_horarios(materia))
    return horarios


def analizar_virtuales_grupo(
    grupo: str,
    periodo: str,
    nivel: str,
    *,
    max_age_hours: float = 24.0,
    force_scrape: bool = False,
) -> list[VirtualClase]:
    horarios = get_horarios_grupo(
        grupo, periodo, nivel, max_age_hours=max_age_hours, force_scrape=force_scrape
    )
    return [
        VirtualClase(
            nrc=h.nrc,
            codigo_materia=f"{h.codigo_conjunto}{h.id_materia}",
            nombre_materia=h.nombre_materia,
            profesor=h.profesor,
            dia=h.dia,
            modalidad=h.modalidad,
            nombre_salon=h.nombre_salon,
        )
        for h in horarios
        if es_virtual(h)
    ]


def analizar_virtuales_materia(
    codigo_materia: str,
    periodo: str,
    nivel: str,
    *,
    max_age_hours: float = 24.0,
    force_scrape: bool = False,
) -> list[NrcVirtual]:
    grupo, id_materia = parse_codigo_materia(codigo_materia)
    horarios = get_horarios_grupo(
        grupo, periodo, nivel, max_age_hours=max_age_hours, force_scrape=force_scrape
    )

    vistos: set[int] = set()
    resultado: list[NrcVirtual] = []
    for h in horarios:
        if h.id_materia != id_materia or not es_virtual(h):
            continue
        if h.nrc in vistos:
            continue
        vistos.add(h.nrc)
        resultado.append(
            NrcVirtual(
                nrc=h.nrc,
                codigo_materia=f"{h.codigo_conjunto}{h.id_materia}",
                profesor=h.profesor,
                dia=h.dia,
                modalidad=h.modalidad,
                nombre_salon=h.nombre_salon,
            )
        )
    return resultado


def analizar_tendencia(
    codigo_materia: str,
    nombre_materia: str | None,
    periodo_base: str,
    nivel: str,
    semestres: int,
    *,
    modalidad_filtro: str | None = None,
    max_age_hours: float = 24.0,
    force_scrape: bool = False,
) -> list[TendenciaPeriodo]:
    grupo, _ = parse_codigo_materia(codigo_materia)
    nombre_lower = nombre_materia.strip().lower() if nombre_materia else None
    filtro_lower = modalidad_filtro.strip().lower() if modalidad_filtro else None
    resultado: list[TendenciaPeriodo] = []

    for periodo in semestres_atras(periodo_base, semestres):
        try:
            horarios = get_horarios_grupo(
                grupo, periodo, nivel, max_age_hours=max_age_hours, force_scrape=force_scrape
            )
        except Exception as exc:
            resultado.append(
                TendenciaPeriodo(periodo=periodo, dias=[], modalidad="N/A", profesores=[], error=str(exc))
            )
            continue

        coincidencias = [h for h in horarios if nombre_lower is None or nombre_lower in h.nombre_materia.lower()]
        if not coincidencias:
            continue

        if filtro_lower == "virtual":
            coincidencias = [h for h in coincidencias if es_virtual(h)]
        elif filtro_lower == "presencial":
            coincidencias = [h for h in coincidencias if not es_virtual(h)]

        if not coincidencias:
            continue

        dias = sorted({h.dia for h in coincidencias})
        profesores = sorted({h.profesor for h in coincidencias})
        virtuales = sum(1 for h in coincidencias if es_virtual(h))
        if virtuales == 0:
            modalidad = "Presencial"
        elif virtuales == len(coincidencias):
            modalidad = "Virtual"
        else:
            modalidad = "Mixta"

        resultado.append(
            TendenciaPeriodo(periodo=periodo, dias=dias, modalidad=modalidad, profesores=profesores)
        )

    return resultado


def _is_full_run(horarios: list[HorarioMateria]) -> bool:
    from ..core.constants import CODIGOS_MATERIAS
    unique = {h.codigo_conjunto for h in horarios}
    return len(unique) >= len(CODIGOS_MATERIAS) * 0.8


def _scrape_all_and_save(periodo: str, nivel: str) -> list[HorarioMateria]:
    from datetime import datetime

    from ..core.constants import CODIGOS_MATERIAS
    from ..infra.paths import default_runs_dir
    from ..infra.progress import try_create_rich_reporter
    from ..run.adapter import ScrapperAdapter
    from ..run.config import ScrapperConfig

    run_dir = default_runs_dir() / datetime.now().strftime("%Y%m%d_%H%M%S")
    config = ScrapperConfig(
        api_url="http://localhost:8000/api/v1",
        api_key=None,
        codigos_materias=list(CODIGOS_MATERIAS),
        nrc_individual=None,
        scrape_monitorias=False,
        send_to_api=False,
        save_local=True,
        output_dir=run_dir,
        datos_periodo=periodo,
        datos_nivel=nivel,
    )
    adapter = ScrapperAdapter(config)
    reporter = try_create_rich_reporter()
    if reporter is not None:
        with reporter:  # type: ignore[attr-defined]
            adapter.progress = reporter  # type: ignore[assignment]
            adapter.run()
    else:
        adapter.run()

    if adapter.stats.horarios_file:
        return _load_horarios_materia(Path(adapter.stats.horarios_file))
    return []


def get_horarios_full(
    periodo: str,
    nivel: str,
    *,
    max_age_hours: float = 24.0,
    force_scrape: bool = False,
) -> list[HorarioMateria]:
    """Devuelve horarios de un run ALL (cache si es reciente y completo, si no scrapea)."""
    if not force_scrape:
        cached = _find_cached_horarios_path(periodo, nivel, max_age_hours)
        if cached is not None:
            cached_path, age_hours = cached
            horarios = _load_horarios_materia(cached_path)
            if _is_full_run(horarios):
                _rprint(f"[dim]cache[/dim] run completo {periodo} de hace {age_hours:.1f}h")
                return horarios
    _rprint(f"[dim]scrape[/dim] iniciando run ALL ({periodo})...")
    return _scrape_all_and_save(periodo, nivel)


def calcular_rangos_nrc(
    nrcs: list[int],
    gap_threshold: int = 100,
) -> list[tuple[int, int, bool]]:
    """Devuelve (inicio, fin, en_uso) para bloques y huecos del espacio NRC.

    Gaps <= gap_threshold se fusionan con el bloque adyacente.
    """
    if not nrcs:
        return []

    sorted_nrcs = sorted(set(nrcs))

    # Agrupar NRCs consecutivos donde el salto <= gap_threshold
    groups: list[tuple[int, int]] = []
    g_start = g_end = sorted_nrcs[0]
    for nrc in sorted_nrcs[1:]:
        if nrc - g_end <= gap_threshold:
            g_end = nrc
        else:
            groups.append((g_start, g_end))
            g_start = g_end = nrc
    groups.append((g_start, g_end))

    # Intercalar bloques usados con huecos
    result: list[tuple[int, int, bool]] = [(groups[0][0], groups[0][1], True)]
    for i in range(1, len(groups)):
        prev_end = groups[i - 1][1]
        curr_start = groups[i][0]
        result.append((prev_end + 1, curr_start - 1, False))
        result.append((curr_start, groups[i][1], True))

    return result
