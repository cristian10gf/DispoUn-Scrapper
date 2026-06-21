from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

from ..core.constants import DEFAULT_PERIODO
from ..infra.logging_utils import configure_logging
from ..infra.paths import default_runs_dir
from ..infra.progress import try_create_rich_reporter
from ..infra.settings import apply_overrides, env, load_json_file, resolve_default_config_path
from ..shared.models import NivelAcademico, PeriodoAcademico
from ..shared.validators import validate_periodo as _validate_periodo

if TYPE_CHECKING:
    from . import ScrapperAdapter

logger = logging.getLogger(__name__)

app = typer.Typer()


def _now_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _parse_codigos(codigos: list[str] | None, all_codigos: list[str]) -> list[str] | None:
    if not codigos:
        return None
    if len(codigos) == 1 and codigos[0].upper() == "ALL":
        return list(all_codigos)
    return [c.upper().strip() for c in codigos if c.strip()]


def _run_with_progress(adapter: ScrapperAdapter, *, use_progress: bool) -> dict[str, Any]:
    if not use_progress:
        return adapter.run()

    reporter = try_create_rich_reporter()
    if reporter is None:
        return adapter.run()

    with reporter:  # type: ignore[attr-defined]
        adapter.progress = reporter  # type: ignore[assignment]
        return adapter.run()


@app.command("nrc")
def nrc(
    nrc_code: Annotated[int, typer.Argument(help="NRC a consultar")],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
) -> None:
    """Consultar información completa de un NRC individual."""
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    from ..core import URL_NRCINFO, getnrcinfo

    console = Console()

    try:
        data = getnrcinfo(str(nrc_code), URL_NRCINFO, datos_periodo=periodo, datos_nivel=nivel)
    except Exception as e:
        typer.echo(f"Error consultando NRC {nrc_code}: {e}", err=True)
        raise typer.Exit(1) from e

    if not data.get("nrc"):
        typer.echo(f"NRC {nrc_code} no encontrado para {periodo} ({nivel}).", err=True)
        raise typer.Exit(1)

    teachers = data.get("teachers") or []
    blocks = data.get("blocks") or []

    # Panel de información general
    info = Table.grid(padding=(0, 2))
    info.add_column(style="dim")
    info.add_column()
    info.add_row("Código",      data.get("classcode", ""))
    info.add_row("NRC",         str(data.get("nrc", nrc_code)))
    info.add_row("Periodo",     f"{periodo} ({nivel})")
    info.add_row("Cupos",       str(data.get("quotas", "")))
    info.add_row("Matriculados",str(data.get("matriculados", "")))
    info.add_row("Profesor(es)","\n".join(t.strip() for t in teachers if t.strip()) or "N/A")

    console.print(Panel(info, title=f"[bold cyan]{data.get('name', '').strip()}[/bold cyan]", border_style="cyan"))

    # Tabla de horarios
    if blocks:
        schedule = Table(title="Horario", show_lines=True)
        schedule.add_column("Día")
        schedule.add_column("Hora")
        schedule.add_column("Salón / Lugar")
        from datetime import datetime
        from ..shared.dia_converter import DIA_CONVERSION_MAP, DIA_NOMBRE

        def _fmt_hora(hora_str: str) -> str:
            parts = [p.strip() for p in hora_str.split(" - ")]
            result = []
            for p in parts:
                try:
                    t = datetime.strptime(p, "%H%M")
                    result.append(f"{p[:2]}:{p[2:]} ({t.strftime('%I:%M %p').lstrip('0')})")
                except Exception:
                    result.append(p)
            return " - ".join(result)

        for block in blocks:
            dia_raw = block[0] if len(block) > 0 else ""
            hora    = block[1] if len(block) > 1 else ""
            salon   = block[2] if len(block) > 2 else ""
            dia_esp = DIA_CONVERSION_MAP.get(dia_raw.upper(), dia_raw.upper())
            dia     = DIA_NOMBRE.get(dia_esp, dia_raw)
            schedule.add_row(dia, _fmt_hora(hora), salon)
        console.print(schedule)
    else:
        console.print("[dim]Sin bloques de horario registrados.[/dim]")


@app.command("run")
def run(
    codigos: Annotated[
        list[str] | None,
        typer.Argument(
            metavar="CODIGO...",
            help="Códigos de materias (ej: IST MAT FIS) o ALL para todos",
        ),
    ] = None,
    api_url: Annotated[str, typer.Option("--api-url", envvar="API_URL")] = "http://localhost:8000/api/v1",
    api_key: Annotated[str | None, typer.Option("--api-key", envvar="SCRAPPER_API_KEY")] = None,
    batch_size: Annotated[int, typer.Option("--batch-size")] = 500,
    timeout: Annotated[int, typer.Option("--timeout")] = 300,
    max_retries: Annotated[int, typer.Option("--max-retries")] = 3,
    monitorias: Annotated[bool, typer.Option("--monitorias")] = False,
    send: Annotated[bool, typer.Option("--send")] = False,
    no_save: Annotated[bool, typer.Option("--no-save")] = False,
    periodo: Annotated[PeriodoAcademico, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    verbose: Annotated[bool, typer.Option("--verbose")] = False,
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    config: Annotated[Path | None, typer.Option("--config")] = None,
) -> None:
    """Ejecutar scraping por códigos y (opcional) monitorías, y enviar a la API."""
    from ..core import CODIGOS_MATERIAS
    from . import ScrapperAdapter, ScrapperConfig

    run_id = _now_id()
    run_dir = (output_dir or default_runs_dir()) / run_id
    configure_logging(verbose=verbose, log_file=run_dir / "run.log")

    only_monitorias = bool(codigos) and len(codigos) == 1 and codigos[0].upper() == "MONITORIAS"
    resolved_codigos = None if only_monitorias else _parse_codigos(codigos, CODIGOS_MATERIAS)

    if send and not api_key:
        api_key = env("SCRAPPER_API_KEY")
    if send and not api_key:
        api_key = typer.prompt("API key", hide_input=True)

    base = ScrapperConfig(
        api_url=api_url,
        api_key=api_key,
        batch_size=batch_size,
        timeout=timeout,
        max_retries=max_retries,
        codigos_materias=resolved_codigos,
        nrc_individual=None,
        scrape_monitorias=monitorias or only_monitorias,
        send_to_api=send,
        save_local=not no_save,
        output_dir=run_dir,
        datos_periodo=periodo,
        datos_nivel=nivel,
    )

    config_path = resolve_default_config_path(config)
    if config_path is not None:
        try:
            file_cfg = load_json_file(config_path)
            base = apply_overrides(base, file_cfg)
        except Exception as e:
            logger.warning(f"No se pudo cargar config {config_path}: {e}")

    adapter = ScrapperAdapter(base)

    if only_monitorias:
        from ..core import URL_MONITORIAS, getMonitorias
        from ..infra.tables import print_table

        typer.echo("Scrapeando monitorias...")
        data = getMonitorias(URL_MONITORIAS)

        if not data:
            typer.echo("No se encontraron monitorias.")
            return

        if not no_save:
            run_dir.mkdir(parents=True, exist_ok=True)
            out = run_dir / f"monitorias_{run_id}.json"
            out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            typer.echo(f"Guardado en {out}")

        _dias_full = {
            "L": "Lunes", "M": "Martes", "X": "Miercoles",
            "J": "Jueves", "V": "Viernes", "S": "Sabado", "D": "Domingo",
        }

        def _fmt_hora(h: str) -> str:
            parts = [p.strip() for p in h.split(" - ")]
            return " - ".join(f"{p[:2]}:{p[2:]}" if len(p) == 4 and p.isdigit() else p for p in parts)

        rows = []
        for item in data:
            materias = item.get("Materias") or []
            asignaturas = item.get("Asignaturas") or []
            monitor = item.get("Persona_Apoyo", "N/A")
            profesores = item.get("Profesores", "N/A")
            materia_str = " / ".join(
                f"{c} {n}".strip() for c, n in zip(materias, asignaturas, strict=False) if c or n
            ) or item.get("Nombre_Grupo", "")

            for horario in item.get("Horario") or []:
                rows.append([
                    materia_str,
                    monitor,
                    profesores,
                    horario.get("lugar", ""),
                    _dias_full.get(horario.get("dia", ""), horario.get("dia", "")),
                    _fmt_hora(horario.get("hora", "")),
                ])

        print_table(
            f"Monitorías — {periodo}",
            ["Materia", "Monitor", "Profesor", "Salón", "Día", "Horario"],
            rows,
        )
        return

    _run_with_progress(adapter, use_progress=not verbose)
