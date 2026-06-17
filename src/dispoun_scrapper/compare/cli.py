from __future__ import annotations

import json
from typing import Annotated

import typer

from ..core.constants import DEFAULT_PERIODO
from ..infra.tables import print_table
from ..shared.models import NivelAcademico
from ..shared.validators import validate_codigo_conjunto, validate_codigo_materia, validate_periodo

app = typer.Typer(no_args_is_help=True)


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
        ["NRC", "Materia", "Profesor", "Día", "Modalidad", "Salón"],
        [[str(r.nrc), r.nombre_materia, r.profesor, r.dia, r.modalidad, r.nombre_salon] for r in resultados],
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
        ["NRC", "Profesor", "Día", "Modalidad", "Salón"],
        [[str(r.nrc), r.profesor, r.dia, r.modalidad, r.nombre_salon] for r in resultados],
    )


@app.command("tendencia")
def tendencia(
    codigo_materia: Annotated[str, typer.Argument(help="Código completo de la materia, ej: ADM11003", callback=validate_codigo_materia)],
    nombre: Annotated[str, typer.Option("--nombre", help="Nombre (o parte) de la materia para filtrar por semestre")],
    semestres: Annotated[int, typer.Option("--semestres", help="Número de semestres regulares a analizar")] = 4,
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    max_age: Annotated[float, typer.Option("--max-age")] = 24.0 * 20,
    force_scrape: Annotated[bool, typer.Option("--force-scrape")] = False,
    as_json: Annotated[bool, typer.Option("--json")] = False,
) -> None:
    """Tendencia de días/modalidad/profesores de una materia a lo largo de N semestres."""
    from .service import analizar_tendencia

    try:
        resultados = analizar_tendencia(
            codigo_materia, nombre, periodo, nivel, semestres,
            max_age_hours=max_age, force_scrape=force_scrape,
        )
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e

    if as_json:
        typer.echo(json.dumps([r.model_dump() for r in resultados], indent=2, ensure_ascii=False))
        return

    if not resultados:
        typer.echo(f"No se encontraron coincidencias para '{nombre}' en los últimos {semestres} semestres.")
        return

    print_table(
        f"Tendencia - {codigo_materia} ({nombre})",
        ["Periodo", "Días", "Modalidad", "Profesores"],
        [[r.periodo, ",".join(r.dias), r.modalidad, ", ".join(r.profesores)] for r in resultados],
    )
