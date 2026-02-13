from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

from .logging_utils import configure_logging
from .paths import default_runs_dir
from .progress import try_create_rich_reporter
from .settings import apply_overrides, env, load_json_file, resolve_default_config_path

logger = logging.getLogger(__name__)

app = typer.Typer(add_completion=True, no_args_is_help=True)


if TYPE_CHECKING:
    from .adapters import ScrapperAdapter


def _now_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _parse_codigos(codigos: list[str] | None, all_codigos: list[str]) -> list[str] | None:
    if not codigos:
        return None
    if len(codigos) == 1 and codigos[0].upper() == "ALL":
        return list(all_codigos)
    return [c.upper().strip() for c in codigos if c.strip()]


@app.command("list-codigos")
def list_codigos() -> None:
    """Listar códigos de materias disponibles."""
    from .core import CODIGOS_MATERIAS

    typer.echo("Códigos de materias disponibles:")
    for i, codigo in enumerate(CODIGOS_MATERIAS, 1):
        typer.echo(f"  {i:2d}. {codigo}")
    typer.echo(f"\nTotal: {len(CODIGOS_MATERIAS)} códigos")


@app.command("ui")
def ui(
    data_file: Annotated[Path | None, typer.Option("--data-file", help="JSON a precargar")] = None,
) -> None:
    """Lanzar interfaz de Streamlit (si está instalada)."""
    try:
        import streamlit.web.cli as stcli  # type: ignore[import-not-found]
    except ImportError as exc:
        typer.echo("Streamlit no está instalado. Instálalo con: uv sync --extra ui", err=True)
        raise typer.Exit(1) from exc

    app_path = Path(__file__).parent / "ui" / "app.py"
    if not app_path.exists():
        typer.echo(f"No se encontró la app de UI en {app_path}", err=True)
        raise typer.Exit(1)

    argv = [
        "streamlit",
        "run",
        str(app_path),
        "--server.headless=true",
        "--browser.gatherUsageStats=false",
    ]
    if data_file is not None:
        os.environ["DISPOUN_SCRAPPER_DATA_FILE"] = str(data_file)

    sys.argv = argv
    raise typer.Exit(stcli.main())


@app.command("nrc")
def nrc(
    nrc_code: Annotated[int, typer.Argument(help="NRC a consultar")],
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO")] = "202610",
    nivel: Annotated[str, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    verbose: Annotated[bool, typer.Option("--verbose")] = False,
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    config: Annotated[Path | None, typer.Option("--config")] = None,
) -> None:
    """Consultar un NRC individual (no envía a API)."""
    from .adapters import ScrapperAdapter, ScrapperConfig

    run_id = _now_id()
    run_dir = (output_dir or default_runs_dir()) / run_id
    log_file = run_dir / "run.log"
    configure_logging(verbose=verbose, log_file=log_file)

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
    no_monitorias: Annotated[bool, typer.Option("--no-monitorias")] = False,
    no_send: Annotated[bool, typer.Option("--no-send")] = False,
    no_save: Annotated[bool, typer.Option("--no-save")] = False,
    periodo: Annotated[str, typer.Option("--periodo", envvar="SCRAPPER_PERIODO")] = "202610",
    nivel: Annotated[str, typer.Option("--nivel", envvar="SCRAPPER_NIVEL")] = "PR",
    verbose: Annotated[bool, typer.Option("--verbose")] = False,
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    config: Annotated[Path | None, typer.Option("--config")] = None,
) -> None:
    """Ejecutar scraping por códigos y (opcional) monitorías, y enviar a la API."""
    from .adapters import ScrapperAdapter, ScrapperConfig
    from .core import CODIGOS_MATERIAS

    run_id = _now_id()
    run_dir = (output_dir or default_runs_dir()) / run_id
    log_file = run_dir / "run.log"
    configure_logging(verbose=verbose, log_file=log_file)

    resolved_codigos = _parse_codigos(codigos, CODIGOS_MATERIAS)

    # Precedencia API key: flag > env (typer) > prompt
    if not no_send and not api_key:
        api_key = env("SCRAPPER_API_KEY")
    if not no_send and not api_key:
        api_key = typer.prompt("API key", hide_input=True)

    base = ScrapperConfig(
        api_url=api_url,
        api_key=api_key,
        batch_size=batch_size,
        timeout=timeout,
        max_retries=max_retries,
        codigos_materias=resolved_codigos,
        nrc_individual=None,
        scrape_monitorias=not no_monitorias,
        send_to_api=not no_send,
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


def _run_with_progress(adapter: ScrapperAdapter, *, use_progress: bool) -> dict[str, Any]:
    if not use_progress:
        return adapter.run()

    reporter = try_create_rich_reporter()
    if reporter is None:
        return adapter.run()

    # reporter es un contexto Rich (start/stop)
    with reporter:  # type: ignore[attr-defined]
        adapter.progress = reporter  # type: ignore[assignment]
        return adapter.run()


def app_main() -> None:
    app()
