from __future__ import annotations

import contextlib
from collections import Counter, defaultdict
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ..core.constants import DEFAULT_PERIODO
from ..shared.models import NivelAcademico
from ..shared.validators import validate_codigo_materia
from ..shared.validators import validate_periodo as _validate_periodo

app = typer.Typer(no_args_is_help=False, invoke_without_command=True, help="Listar materias, NRCs y códigos disponibles.")
console = Console()


@app.callback()
def ls(ctx: typer.Context) -> None:
    """Listar códigos disponibles.

    Uso: `dispoun ls` (lista códigos) o `dispoun ls <subcmd> ...`.
    """
    if ctx.invoked_subcommand is not None:
        return
    _list_all_codigos()



@app.command("codigo")
def codigo(
    codigo: Annotated[
        str,
        typer.Argument(help="Codigo de conjunto (ej: IST) para ver sus materias y NRCs"),
    ],
    periodo: Annotated[
        str,
        typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo, help="Período académico (AAAASS)"),
    ] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL", help="Nivel académico")] = "PR",
) -> None:
    """Listar materias y NRCs para un código de conjunto (ej: IST)."""
    _list_codigo(codigo.upper(), periodo, nivel)


@app.command("materia")
def materia(
    codigo: Annotated[
        list[str],
        typer.Argument(
            metavar="CODIGO",
            help="Código de materia (ej: IST1234 o 'IST 1234') para ver todos sus NRCs",
        ),
    ],
    periodo: Annotated[
        str,
        typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo, help="Período académico (AAAASS)"),
    ] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL", help="Nivel académico")] = "PR",
) -> None:
    """Mostrar todos los NRCs de una materia con su información completa."""
    codigo_str = validate_codigo_materia(" ".join(codigo))
    _list_materia(codigo_str, periodo, nivel)


def _list_all_codigos() -> None:
    from ..core import CODIGOS_MATERIAS

    codigos = sorted(CODIGOS_MATERIAS)
    cols = 6
    table = Table(
        title=f"Códigos de materias disponibles  [dim]({len(codigos)} total)[/dim]",
        show_header=False,
        box=None,
        padding=(0, 3),
    )
    for _ in range(cols):
        table.add_column(style="cyan bold")

    for i in range(0, len(codigos), cols):
        chunk = codigos[i : i + cols]
        table.add_row(*chunk, *[""] * (cols - len(chunk)))

    console.print()
    console.print(table)
    console.print()


def _list_codigo(codigo: str, periodo: str, nivel: NivelAcademico) -> None:
    from ..core import V2_NRCINFO, getmateriasinfo

    console.print(f"[dim]Consultando [bold]{codigo}[/bold] en SIA ({periodo})...[/dim]")

    try:
        materias_data = getmateriasinfo(codigo, V2_NRCINFO, datos_periodo=periodo, datos_nivel=nivel)
    except Exception as e:
        typer.echo(f"Error consultando SIA: {e}", err=True)
        raise typer.Exit(1) from e

    if not materias_data:
        typer.echo(f"No se encontraron materias para el código {codigo} en {periodo}.")
        return

    # Group NRCs by subject code (e.g. "IST 1234")
    grupos: dict[str, list[dict]] = defaultdict(list)
    for m in materias_data:
        grupos[m.get("codigo", "?")].append(m)

    table = Table(
        title=f"Materias [bold cyan]{codigo}[/bold cyan]  [dim]período {periodo}[/dim]",
        show_lines=True,
    )
    table.add_column("Código", style="bold cyan", no_wrap=True)
    table.add_column("Nombre")
    table.add_column("Profesor(es)", style="green")
    table.add_column("NRCs", style="yellow", no_wrap=True)
    table.add_column("Modalidad", no_wrap=True)
    table.add_column("Cupos", justify="right")

    for cod, nrcs_list in sorted(grupos.items()):
        nombre = nrcs_list[0].get("nombre", "")

        # All distinct professors across all horarios for this subject code,
        # each on its own line (frequency-sorted for stable ordering).
        prof_counter: Counter[str] = Counter()
        for m in nrcs_list:
            for h in m.get("horarios", []):
                p = h.get("profesor", "").strip()
                if p:
                    prof_counter[p] += 1
        all_profs = "\n".join(p for p, _ in prof_counter.most_common()) or "—"

        nrcs = [m.get("nrc", "?") for m in nrcs_list]
        nrc_str = "\n".join(", ".join(nrcs[i : i + 4]) for i in range(0, len(nrcs), 4))

        # Most common modalidad; mark mixed with (*)
        modal_counter: Counter[str] = Counter(
            m.get("modalidad", "") for m in nrcs_list if m.get("modalidad")
        )
        if modal_counter:
            top_modal = modal_counter.most_common(1)[0][0]
            modalidad_str = top_modal + (" [dim](*)[/dim]" if len(modal_counter) > 1 else "")
        else:
            modalidad_str = "—"

        # Total available spots
        cupos_total = 0
        for m in nrcs_list:
            with contextlib.suppress(ValueError, TypeError):
                cupos_total += int(m.get("cupos", 0) or 0)
        cupos_str = str(cupos_total) if cupos_total > 0 else "—"

        table.add_row(cod, nombre, all_profs, nrc_str, modalidad_str, cupos_str)

    console.print(table)
    console.print(f"[dim]{len(grupos)} materia(s), {len(materias_data)} NRC(s) en total[/dim]")


def _fmt_hora(hora_str: str) -> str:
    """Convierte 'HHMM' en 'HH:MM' dentro de un rango 'HHMM - HHMM'."""
    parts = [p.strip() for p in hora_str.split(" - ")]
    result: list[str] = []
    for p in parts:
        if len(p) == 4 and p.isdigit():
            result.append(f"{p[:2]}:{p[2:]}")
        else:
            result.append(p)
    return " - ".join(result)


def _nrc_horarios_str(nrc: dict) -> str:
    """Une los horarios de un NRC como 'Día HH:MM-HH:MM (lugar)' uno por línea."""
    from ..shared.dia_converter import DIA_NOMBRE, expand_dia_compuesto

    horarios = nrc.get("horarios") or []
    lines: list[str] = []
    for h in horarios:
        dia_raw = (h.get("dia") or "").strip()
        # Expand compound codes (e.g. MWF, MTWRF) into individual days and
        # convert to full Spanish names. Fall back to the raw code on error.
        try:
            dias = expand_dia_compuesto(dia_raw)
            dia_names = [DIA_NOMBRE.get(d, d) for d in dias]
            dia_full = " / ".join(dia_names)
        except Exception:
            dia = dia_raw.upper()
            dia_full = DIA_NOMBRE.get(dia, dia)
        hora = _fmt_hora(h.get("hora", ""))
        lugar = (h.get("lugar") or "").strip()
        lines.append(f"{dia_full} {hora}" + (f" ({lugar})" if lugar else ""))
    return "\n".join(lines) if lines else "—"


def _nrc_profesores_str(nrc: dict) -> str:
    """Profesores únicos de un NRC, ordenados por frecuencia, uno por línea."""
    counter: Counter[str] = Counter()
    for h in nrc.get("horarios") or []:
        p = (h.get("profesor") or "").strip()
        if p:
            counter[p] += 1
    return "\n".join(p for p, _ in counter.most_common()) or "—"


def _list_materia(codigo: str, periodo: str, nivel: NivelAcademico) -> None:
    """Muestra una tabla con la información completa de cada NRC de una materia."""
    from ..core import V2_NRCINFO, getmateriasinfo

    # El código puede llegar como "IST1234" o "IST 1234"; el SIA espera el código
    # de conjunto (IST) en la consulta, así que extraemos las letras iniciales.
    conjunto = "".join(ch for ch in codigo if ch.isalpha())
    if not conjunto:
        typer.echo(f"Código de materia inválido: '{codigo}'.", err=True)
        raise typer.Exit(1)

    console.print(f"[dim]Consultando [bold]{codigo}[/bold] en SIA ({periodo})...[/dim]")

    try:
        materias_data = getmateriasinfo(conjunto, V2_NRCINFO, datos_periodo=periodo, datos_nivel=nivel)
    except Exception as e:
        typer.echo(f"Error consultando SIA: {e}", err=True)
        raise typer.Exit(1) from e

    # Filtrar al código de materia exacto (case-insensitive, ignorando espacios/guiones)
    def _norm(s: str) -> str:
        return "".join(ch for ch in s.upper() if ch.isalnum())

    target = _norm(codigo)
    nrcs = [m for m in materias_data if _norm(m.get("codigo", "")) == target]

    if not nrcs:
        typer.echo(f"No se encontraron NRCs para la materia {codigo} en {periodo} ({nivel}).")
        return

    nrcs.sort(key=lambda m: int(m.get("nrc", 0) or 0))

    nombre = nrcs[0].get("nombre", "")
    table = Table(
        title=f"NRCs de [bold cyan]{codigo}[/bold cyan] — {nombre}  [dim]período {periodo}[/dim]",
        show_lines=True,
    )
    table.add_column("NRC", style="bold yellow", no_wrap=True, justify="right")
    table.add_column("Grupo", no_wrap=True, justify="right")
    table.add_column("Modalidad", no_wrap=True)
    table.add_column("Cupos", justify="right")
    table.add_column("Matriculados", justify="right")
    table.add_column("Profesor(es)", style="green")
    table.add_column("Horario")

    for nrc in nrcs:
        cupos = nrc.get("cupos", "—") or "—"
        matriculados = nrc.get("matriculados", "—") or "—"
        modalidad = nrc.get("modalidad", "—") or "—"
        grupo = str(nrc.get("grupo", "—"))
        table.add_row(
            str(nrc.get("nrc", "?")),
            grupo,
            modalidad,
            str(cupos),
            str(matriculados),
            _nrc_profesores_str(nrc),
            _nrc_horarios_str(nrc),
        )

    console.print(table)
    console.print(f"[dim]{len(nrcs)} NRC(s) en {codigo}[/dim]")
