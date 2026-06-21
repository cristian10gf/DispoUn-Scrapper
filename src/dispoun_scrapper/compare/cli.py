from __future__ import annotations

import bisect
import json
from typing import Annotated

import typer

from ..core.constants import DEFAULT_PERIODO
from ..infra.tables import print_table
from ..shared.dia_converter import dia_nombre_completo
from ..shared.models import NivelAcademico
from ..shared.validators import validate_codigo_conjunto, validate_codigo_materia, validate_periodo

app = typer.Typer(no_args_is_help=True, help="Analizar y comparar horarios entre períodos.")


@app.command("virtuales-grupo")
def virtuales_grupo(
    grupo: Annotated[str, typer.Argument(help="Código de grupo de materias, ej: IST", callback=validate_codigo_conjunto)],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    max_age: Annotated[float, typer.Option("--max-age", help="Horas máx. de antigüedad de un run local reutilizable")] = 24.0,
    force_scrape: Annotated[bool, typer.Option("--force-scrape")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Listar clases virtuales de un grupo de materias (ej: IST)."""
    from .service import analizar_virtuales_grupo

    resultados = analizar_virtuales_grupo(
        grupo.upper(), periodo, nivel, max_age_hours=max_age, force_scrape=force_scrape
    )

    if as_json:
        typer.echo(json.dumps([r.model_dump() for r in resultados], indent=2, ensure_ascii=False))
        return

    if not resultados:
        typer.echo(f"No se encontraron clases virtuales para el grupo {grupo.upper()} en {periodo}.")
        return

    print_table(
        f"Clases virtuales - Grupo {grupo.upper()} ({periodo})",
        ["NRC", "Código", "Materia", "Profesor", "Día", "Modalidad", "Salón"],
        [[str(r.nrc), r.codigo_materia, r.nombre_materia, r.profesor, dia_nombre_completo(r.dia), r.modalidad, r.nombre_salon] for r in resultados],
    )


@app.command("virtuales-materia")
def virtuales_materia(
    codigo_materia: Annotated[str, typer.Argument(help="Código completo de la materia, ej: ADM11003", callback=validate_codigo_materia)],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    max_age: Annotated[float, typer.Option("--max-age")] = 24.0,
    force_scrape: Annotated[bool, typer.Option("--force-scrape")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Listar NRCs con clases virtuales de una materia específica (ej: ADM11003)."""
    from .service import analizar_virtuales_materia

    try:
        resultados = analizar_virtuales_materia(
            codigo_materia, periodo, nivel, max_age_hours=max_age, force_scrape=force_scrape
        )
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e

    if as_json:
        typer.echo(json.dumps([r.model_dump() for r in resultados], indent=2, ensure_ascii=False))
        return

    if not resultados:
        typer.echo(f"No se encontraron NRCs virtuales para {codigo_materia} en {periodo}.")
        return

    print_table(
        f"NRCs virtuales - {codigo_materia} ({periodo})",
        ["NRC", "Código", "Profesor", "Día", "Modalidad", "Salón"],
        [[str(r.nrc), r.codigo_materia, r.profesor, dia_nombre_completo(r.dia), r.modalidad, r.nombre_salon] for r in resultados],
    )


@app.command("tendencia")
def tendencia(
    codigo_materia: Annotated[str, typer.Argument(help="Código completo de la materia, ej: ADM11003", callback=validate_codigo_materia)],
    nombre: Annotated[str | None, typer.Option("--nombre", help="Nombre (o parte) de la materia para filtrar por semestre")] = None,
    semestres: Annotated[int, typer.Option("--semestres", help="Número de semestres regulares a analizar")] = 4,
    modalidad: Annotated[str | None, typer.Option("--modalidad", help="Filtrar horarios por modalidad: Presencial o Virtual")] = None,
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    max_age: Annotated[float, typer.Option("--max-age")] = 24.0 * 20,
    force_scrape: Annotated[bool, typer.Option("--force-scrape")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Tendencia de días/modalidad/profesores de una materia a lo largo de N semestres."""
    from .service import analizar_tendencia

    if modalidad and modalidad.lower() not in {"presencial", "virtual"}:
        raise typer.BadParameter("--modalidad debe ser 'Presencial' o 'Virtual'")

    try:
        resultados = analizar_tendencia(
            codigo_materia, nombre, periodo, nivel, semestres,
            modalidad_filtro=modalidad, max_age_hours=max_age, force_scrape=force_scrape,
        )
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e

    if as_json:
        typer.echo(json.dumps([r.model_dump() for r in resultados], indent=2, ensure_ascii=False))
        return

    if not resultados:
        filtro = f"'{nombre}'" if nombre else codigo_materia
        typer.echo(f"No se encontraron coincidencias para {filtro} en los últimos {semestres} semestres.")
        return

    titulo = f"{codigo_materia} ({nombre})" if nombre else codigo_materia
    print_table(
        f"Tendencia - {titulo}",
        ["Periodo", "Días", "Modalidad", "Profesores"],
        [[r.periodo, ", ".join(dia_nombre_completo(d) for d in r.dias), r.modalidad, ", ".join(r.profesores)] for r in resultados],
    )


@app.command("free")
def free(
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    max_age: Annotated[float, typer.Option("--max-age", help="Horas máx. de antigüedad de un run ALL reutilizable")] = 168.0,
    force_scrape: Annotated[bool, typer.Option("--force-scrape")] = False,
    gap: Annotated[int, typer.Option("--gap", help="Salto mínimo entre NRCs para considerarlo un hueco separado")] = 10,
    step: Annotated[int, typer.Option("--step", help="Tamaño máximo de un segmento en la tabla (divide segmentos grandes)")] = 1000,
) -> None:
    """Mapa visual de rangos NRC en uso y huecos numéricos (usa o fuerza un run ALL)."""
    from rich.console import Console
    from rich.table import Table
    from rich.text import Text

    from .service import calcular_rangos_nrc, get_horarios_full

    console = Console()
    typer.echo(f"Cargando horarios {periodo} ({nivel})...")
    horarios = get_horarios_full(periodo, nivel, max_age_hours=max_age, force_scrape=force_scrape)

    if not horarios:
        typer.echo("No se encontraron horarios.")
        return

    nrcs = [h.nrc for h in horarios]
    segmentos = calcular_rangos_nrc(nrcs, gap_threshold=gap)

    min_nrc = segmentos[0][0]
    max_nrc = segmentos[-1][1]

    # Bitmap horizontal — una línea por cada sección de `step` NRCs
    bar_width = min(console.width - 4, 120)
    console.print()
    section_start = min_nrc
    while section_start <= max_nrc:
        section_end = min(section_start + step - 1, max_nrc)
        section_range = section_end - section_start + 1

        label_l = str(section_start)
        label_r = str(section_end)
        pad = max(bar_width - len(label_l) - len(label_r), 1)
        header = Text()
        header.append(f"  {label_l}", style="dim")
        header.append("─" * pad, style="dim")
        header.append(label_r, style="dim")

        bar = Text("  ")
        for col in range(bar_width):
            col_start = section_start + int(col * section_range / bar_width)
            col_end = section_start + int((col + 1) * section_range / bar_width) - 1
            used = any(
                s <= col_end and e >= col_start and is_used
                for s, e, is_used in segmentos
            )
            bar.append("█" if used else "░", style="bold green" if used else "red dim")

        console.print(header)
        console.print(bar)
        section_start = section_end + 1

    console.print(Text(f"  █ En uso  ░ Libre  (--gap {gap}  --step {step})", style="dim"))
    console.print()

    # Tabla de rangos
    sorted_nrcs = sorted(set(nrcs))
    table = Table(title=f"Rangos NRC · {periodo} ({nivel})", show_lines=False)
    table.add_column("#", style="dim", width=4, justify="right")
    table.add_column("Inicio", justify="right")
    table.add_column("Fin", justify="right")
    table.add_column("Tamaño", justify="right")
    table.add_column("NRCs", justify="right")
    table.add_column("Estado")

    for i, (start, end, is_used) in enumerate(segmentos, 1):
        size = end - start + 1
        if is_used:
            lo = bisect.bisect_left(sorted_nrcs, start)
            hi = bisect.bisect_right(sorted_nrcs, end)
            nrcs_count = str(hi - lo)
            status = Text("EN USO", style="bold green")
        else:
            nrcs_count = "—"
            status = Text("LIBRE", style="bold red")
        table.add_row(str(i), str(start), str(end), str(size), nrcs_count, status)

    console.print(table)

    used_blocks = sum(1 for _, _, u in segmentos if u)
    free_blocks = len(segmentos) - used_blocks
    console.print(
        f"\n  {used_blocks} bloques en uso · {free_blocks} huecos · {len(sorted_nrcs)} NRCs únicos",
        style="dim",
    )
