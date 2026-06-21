from __future__ import annotations

import time
from datetime import datetime
from typing import Annotated

import typer
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

from ..core import URL_NRCINFO, getnrcinfo
from ..core.constants import DEFAULT_PERIODO
from ..shared.models import NivelAcademico
from ..shared.validators import validate_codigo_conjunto
from ..shared.validators import validate_periodo as _validate_periodo

console = Console()
app = typer.Typer(no_args_is_help=True, help="Monitorear cupos de NRCs en tiempo real.")

_HTTP_TIMEOUT = 10.0


def _parse_int(value: object) -> int | None:
    s = str(value).strip()
    if ":" in s:
        s = s.split(":")[-1].strip()
    try:
        return int(s)
    except ValueError:
        return None


def _cupos_style(cupos: int) -> str:
    if cupos <= 2:
        return "bold red"
    if cupos < 10:
        return "bold yellow"
    return "bold green"


def _delta_text(cupos: int, prev_cupos: int, mat: int, prev_mat: int) -> Text:
    """Genera el texto de delta considerando cupos y matriculados juntos."""
    delta_cupos = cupos - prev_cupos
    delta_mat = mat - prev_mat
    out = Text()

    if delta_cupos == 0 and delta_mat == 0:
        return out

    out.append("  -- ", style="dim")

    parts: list[tuple[str, str]] = []

    if delta_cupos != 0:
        sign = "+" if delta_cupos > 0 else ""
        # cupos sube → verde (más disponibilidad), baja → rojo
        style = "green" if delta_cupos > 0 else "red"
        parts.append((f"{sign}{delta_cupos} cupos", style))

    if delta_mat != 0:
        sign = "+" if delta_mat > 0 else ""
        # mat sube → alguien se matriculó (malo si cupos=0), baja → alguien salió (oportunidad)
        if delta_mat < 0:
            parts.append((f"{sign}{delta_mat} mat", "green"))
        else:
            style = "red" if cupos == 0 else "yellow"
            parts.append((f"{sign}{delta_mat} mat", style))

    for i, (label, style) in enumerate(parts):
        if i:
            out.append("  ", style="dim")
        out.append(label, style=style)

    return out


def _fmt_elapsed(seconds: float) -> str:
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def _render(
    nrc_code: int, name: str, teacher: str, blocks: list, cupos: int, mat: int,
    delta: Text, elapsed: float, stable: float,
) -> Panel:
    body = Text()
    body.append(f"Prof: {teacher.strip()}\n")

    schedule = " ".join(
        f"({b[0]} {str(b[1]).strip()})"
        for b in blocks
        if len(b) >= 2
    )
    body.append(schedule)
    body.append("  cupos: ")
    body.append(str(cupos), style=_cupos_style(cupos))
    body.append(f"  mat: {mat}", style="dim")
    body.append_text(delta)
    body.append(f"\ntotal: {_fmt_elapsed(elapsed)}", style="dim")
    body.append(f"  sin cambios: {_fmt_elapsed(stable)}", style="dim")

    return Panel(body, title=f"NRC {nrc_code} · {name.strip()}", border_style="dim")


@app.command("free")
def free(
    nrc_code: Annotated[int, typer.Argument(help="NRC a monitorear")],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    timeout: Annotated[float, typer.Option("--timeout", help="Segundos entre consultas")] = 1.5,
) -> None:
    """Monitorear cupos y matriculados de un NRC en tiempo real."""
    prev_cupos: int | None = None
    prev_mat: int | None = None
    start = datetime.now()
    last_change = datetime.now()

    try:
        with Live(console=console, refresh_per_second=4) as live:
            while True:
                try:
                    data = getnrcinfo(
                        str(nrc_code),
                        URL_NRCINFO,
                        datos_periodo=periodo,
                        datos_nivel=nivel,
                        timeout=_HTTP_TIMEOUT,
                    )
                    cupos = _parse_int(data.get("quotas"))
                    mat = _parse_int(data.get("matriculados"))

                    if cupos is None or mat is None:
                        live.update(Text(
                            f"No se pudo leer datos: cupos={data.get('quotas')!r} mat={data.get('matriculados')!r}",
                            style="red",
                        ))
                        time.sleep(timeout)
                        continue

                    delta = (
                        _delta_text(cupos, prev_cupos, mat, prev_mat)
                        if prev_cupos is not None and prev_mat is not None
                        else Text()
                    )
                    if cupos != prev_cupos or mat != prev_mat:
                        last_change = datetime.now()
                    prev_cupos = cupos
                    prev_mat = mat

                    now = datetime.now()
                    teachers = data.get("teachers") or []
                    live.update(_render(
                        nrc_code=nrc_code,
                        name=data.get("name", ""),
                        teacher=teachers[0] if teachers else "N/A",
                        blocks=data.get("blocks", []),
                        cupos=cupos,
                        mat=mat,
                        delta=delta,
                        elapsed=(now - start).total_seconds(),
                        stable=(now - last_change).total_seconds(),
                    ))
                except Exception as e:
                    live.update(Text(f"Error: {e}", style="red"))

                time.sleep(timeout)
    except KeyboardInterrupt:
        pass


@app.command("ocultos")
def ocultos(
    grupo: Annotated[str, typer.Argument(help="Código de grupo, ej: IST", callback=validate_codigo_conjunto)],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    max_age: Annotated[float, typer.Option("--max-age", help="Horas máx. de antigüedad de un run ALL reutilizable")] = 168.0,
    force_scrape: Annotated[bool, typer.Option("--force-scrape")] = False,
    expand: Annotated[int, typer.Option("--expand", help="NRCs extra a explorar en cada extremo del rango conocido")] = 50,
    max_gap: Annotated[int, typer.Option("--max-gap", help="Tamaño máximo de hueco a escanear NRC por NRC")] = 10,
) -> None:
    """Detectar NRCs ocultos/nuevos en el rango de un grupo de materias."""
    from ..compare.service import get_horarios_full

    grupo = grupo.upper()
    console.print(f"Cargando horarios completos {periodo} ({nivel})...")
    horarios = get_horarios_full(periodo, nivel, max_age_hours=max_age, force_scrape=force_scrape)

    if not horarios:
        typer.echo("No se encontraron horarios.")
        return

    # NRCs del grupo en el dataset completo
    grupo_nrcs = {h.nrc for h in horarios if h.codigo_conjunto == grupo}
    if not grupo_nrcs:
        typer.echo(f"No se encontraron NRCs para el grupo {grupo}.")
        return

    min_nrc = min(grupo_nrcs)
    max_nrc = max(grupo_nrcs)
    exp_min = max(1, min_nrc - expand)
    exp_max = max_nrc + expand

    console.print(
        f"\n[bold]{grupo}[/bold]: {len(grupo_nrcs)} NRCs conocidos en [{min_nrc}–{max_nrc}]"
    )
    console.print(f"Rango expandido: [{exp_min}–{exp_max}] (±{expand})\n")

    # Huecos: números del rango expandido ausentes en el dataset
    missing = sorted(set(range(exp_min, exp_max + 1)) - grupo_nrcs)
    if not missing:
        console.print("[green]No hay huecos en el rango expandido.[/green]")
        return

    # Agrupar consecutivos
    gaps: list[list[int]] = []
    current: list[int] = [missing[0]]
    for n in missing[1:]:
        if n - current[-1] == 1:
            current.append(n)
        else:
            gaps.append(current)
            current = [n]
    gaps.append(current)

    scannable = [g for g in gaps if len(g) < max_gap]
    skipped = len(gaps) - len(scannable)
    total_scan = sum(len(g) for g in scannable)

    console.print(
        f"[dim]{len(gaps)} huecos · {len(scannable)} escaneables (<{max_gap} NRCs)"
        + (f" · {skipped} omitidos (demasiado grandes)" if skipped else "")
        + f" · {total_scan} NRCs a consultar[/dim]\n"
    )

    if not scannable:
        console.print(
            f"[yellow]Todos los huecos tienen ≥{max_gap} NRCs. Usa --max-gap para ampliar.[/yellow]"
        )
        return

    # Escaneo NRC por NRC con delay
    found: list[dict] = []
    for gap in scannable:
        console.print(f"[dim]── hueco [{gap[0]}–{gap[-1]}] ({len(gap)} NRCs)[/dim]")
        for nrc in gap:
            try:
                data = getnrcinfo(
                    str(nrc),
                    URL_NRCINFO,
                    datos_periodo=periodo,
                    datos_nivel=nivel,
                    timeout=_HTTP_TIMEOUT,
                )
            except Exception as e:
                console.print(f"  [dim]{nrc}[/dim] [red]error: {e}[/red]")
                time.sleep(2.0)
                continue

            if data and data.get("nrc"):
                teachers = data.get("teachers") or []
                teacher = teachers[0].strip() if teachers else "N/A"
                name = (data.get("name") or "").strip()
                code = (data.get("classcode") or "").strip()
                quotas = data.get("quotas", "?")
                mat = data.get("matriculados", "?")

                line = Text()
                line.append(f"  {nrc} ", style="bold green")
                line.append("✓ ", style="bold green")
                line.append(f"{code} · {name} · {teacher} · cupos:{quotas} mat:{mat}")
                console.print(line)
                found.append({"nrc": nrc, "code": code, "name": name, "teacher": teacher})
            else:
                console.print(f"  [dim]{nrc} · no existe[/dim]")

            time.sleep(2.0)

    console.print()
    if found:
        console.print(f"[bold green]{len(found)} NRC(s) oculto(s) encontrado(s):[/bold green]")
        for r in found:
            console.print(f"  NRC {r['nrc']} · {r['code']} · {r['name']} · {r['teacher']}")
    else:
        console.print("[dim]No se encontraron NRCs ocultos en los huecos escaneados.[/dim]")
