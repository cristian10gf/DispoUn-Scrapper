from __future__ import annotations

import os
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from .compare.cli import app as compare_app
from .ls.cli import app as ls_app
from .run.cli import app as run_app
from .watch.cli import app as watch_app

console = Console()

_VERSION = version("dispoun-scrapper")


def _version_callback(value: bool) -> None:
    if value:
        v = Text()
        v.append("dispoun-scrapper ", style="bold cyan")
        v.append(f"v{_VERSION}", style="bold green")
        console.print(v)
        raise typer.Exit()


app = typer.Typer(
    add_completion=True,
    no_args_is_help=False,
    rich_markup_mode="rich",
    help="Scraper de horarios SIA-UN y herramientas de análisis.",
)
app.add_typer(run_app)
app.add_typer(compare_app, name="compare")
app.add_typer(ls_app, name="ls")
app.add_typer(watch_app, name="watch")


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    _version: Annotated[
        bool | None,
        typer.Option("--version", "-V", callback=_version_callback, is_eager=True, help="Mostrar versión."),
    ] = None,
) -> None:
    if ctx.invoked_subcommand is None:
        console.print(
            Panel.fit(
                "\n".join([
                    "[bold cyan]dispoun-scrapper[/bold cyan] [green]v" + _VERSION + "[/green]",
                    "",
                    "  [bold]run[/bold]      Scrapear horarios del SIA-UN",
                    "  [bold]ls[/bold]       Listar materias y NRCs por código",
                    "  [bold]compare[/bold]  Analizar clases virtuales y tendencias",
                    "  [bold]watch[/bold]    Monitorear cupos de un NRC en tiempo real",
                    "  [bold]ui[/bold]       Interfaz Streamlit",
                    "",
                    "[dim]Usa [bold]--help[/bold] en cualquier subcomando para más detalles.[/dim]",
                ]),
                title="[bold]DispoUn Scrapper[/bold]",
                border_style="cyan",
            )
        )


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
