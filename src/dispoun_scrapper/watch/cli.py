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
