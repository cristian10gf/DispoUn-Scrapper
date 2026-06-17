from __future__ import annotations

import os
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Annotated

import typer

from .compare.cli import app as compare_app
from .run.cli import app as run_app
from .watch.cli import app as watch_app

app = typer.Typer(add_completion=True, no_args_is_help=True)
app.add_typer(run_app)
app.add_typer(compare_app, name="compare")
app.add_typer(watch_app, name="watch")


@app.command("version")
def show_version() -> None:
    """Mostrar la versión instalada."""
    typer.echo(version("dispoun-scrapper"))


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


def app_main() -> None:
    app()
