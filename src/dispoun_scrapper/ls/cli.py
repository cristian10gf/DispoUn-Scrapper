from __future__ import annotations

import contextlib
from collections import Counter, defaultdict
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from ..core.constants import DEFAULT_PERIODO
from ..shared.models import NivelAcademico
from ..shared.validators import validate_periodo as _validate_periodo

app = typer.Typer(no_args_is_help=False, invoke_without_command=True, help="Listar materias, NRCs y códigos disponibles.")
console = Console()


@app.callback()
def ls(
    ctx: typer.Context,
    codigo: Annotated[
        str | None,
        typer.Argument(help="Codigo de conjunto (ej: IST) para ver sus materias y NRCs"),
    ] = None,
    periodo: Annotated[
        str,
        typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo, help="Período académico (AAAASS)"),
    ] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL", help="Nivel académico")] = "PR",
) -> None:
    """Listar códigos disponibles, o las materias/NRCs de un código específico."""
    if ctx.invoked_subcommand is not None:
        return
    if codigo is None:
        _list_all_codigos()
    else:
        _list_codigo(codigo.upper(), periodo, nivel)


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


def _list_codigo(codigo: str, periodo: str, nivel: str) -> None:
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

        # Most common professors across all horarios for this subject code
        prof_counter: Counter[str] = Counter()
        for m in nrcs_list:
            for h in m.get("horarios", []):
                p = h.get("profesor", "").strip()
                if p:
                    prof_counter[p] += 1
        top_profs = ", ".join(p for p, _ in prof_counter.most_common(2)) or "—"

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

        table.add_row(cod, nombre, top_profs, nrc_str, modalidad_str, cupos_str)

    console.print(table)
    console.print(f"[dim]{len(grupos)} materia(s), {len(materias_data)} NRC(s) en total[/dim]")
