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


@app.command("list-codigos")
def list_codigos() -> None:
    """Listar códigos de materias disponibles."""
    from ..core import CODIGOS_MATERIAS

    typer.echo("Códigos de materias disponibles:")
    for i, codigo in enumerate(CODIGOS_MATERIAS, 1):
        typer.echo(f"  {i:2d}. {codigo}")
    typer.echo(f"\nTotal: {len(CODIGOS_MATERIAS)} códigos")


@app.command("nrc")
def nrc(
    nrc_code: Annotated[int, typer.Argument(help="NRC a consultar")],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO", callback=_validate_periodo)] = DEFAULT_PERIODO,
    nivel: Annotated[NivelAcademico, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    verbose: Annotated[bool, typer.Option("--verbose")] = False,
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    config: Annotated[Path | None, typer.Option("--config")] = None,
) -> None:
    """Consultar un NRC individual (no envía a API)."""
    from . import ScrapperAdapter, ScrapperConfig

    run_id = _now_id()
    run_dir = (output_dir or default_runs_dir()) / run_id
    configure_logging(verbose=verbose, log_file=run_dir / "run.log")

    base = ScrapperConfig(
        api_url="http://localhost:8000/api/v1",
        api_key=None,
        nrc_individual=nrc_code,
        codigos_materias=None,
        scrape_monitorias=False,
        send_to_api=False,
        save_local=True,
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
    result = adapter.run()
    typer.echo(json.dumps(result, indent=2, ensure_ascii=False, default=str))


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

    resolved_codigos = _parse_codigos(codigos, CODIGOS_MATERIAS)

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
        scrape_monitorias=monitorias,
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
    _run_with_progress(adapter, use_progress=not verbose)
