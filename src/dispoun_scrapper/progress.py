from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, Self


class ProgressReporter(Protocol):
    def codes_start(self, *, total_codigos: int) -> None: ...

    def code_start(self, *, codigo: str, index: int, total: int) -> None: ...

    def code_set_total_materias(self, *, codigo: str, total_materias: int) -> None: ...

    def code_materia_done(
        self,
        *,
        codigo: str,
        materias_done: int,
        materias_total: int,
        nrcs_total: int,
        horarios_total: int,
        elapsed_seconds: float,
        current_nrc: str | None,
    ) -> None: ...

    def code_done(
        self,
        *,
        codigo: str,
        index: int,
        total: int,
        nrcs_total: int,
        horarios_total: int,
        elapsed_seconds: float,
        materias_con_horario: int,
        materias_total: int,
    ) -> None: ...

    def monitorias_start(self, *, total_monitorias: int) -> None: ...

    def monitoria_done(self, *, monitorias_done: int, monitorias_total: int, nrcs_total: int, horarios_total: int) -> None: ...

    def send_start(self, *, total_batches: int, nrcs_total: int, horarios_total: int) -> None: ...

    def send_batch_done(
        self,
        *,
        batches_done: int,
        batches_total: int,
        enviados_total: int,
        errores_total: int,
        nrcs_total: int,
        horarios_total: int,
    ) -> None: ...

    def finalize(
        self,
        *,
        nrcs_total: int,
        horarios_total: int,
        enviados_total: int,
        errores_total: int,
        inicio: datetime,
        fin: datetime,
        horarios_file: str | None,
    ) -> None: ...


@dataclass(slots=True)
class NullProgressReporter:
    def codes_start(self, *, total_codigos: int) -> None:
        return

    def code_start(self, *, codigo: str, index: int, total: int) -> None:
        return

    def code_set_total_materias(self, *, codigo: str, total_materias: int) -> None:
        return

    def code_materia_done(
        self,
        *,
        codigo: str,
        materias_done: int,
        materias_total: int,
        nrcs_total: int,
        horarios_total: int,
        elapsed_seconds: float,
        current_nrc: str | None,
    ) -> None:
        return

    def code_done(
        self,
        *,
        codigo: str,
        index: int,
        total: int,
        nrcs_total: int,
        horarios_total: int,
        elapsed_seconds: float,
        materias_con_horario: int,
        materias_total: int,
    ) -> None:
        return

    def monitorias_start(self, *, total_monitorias: int) -> None:
        return

    def monitoria_done(self, *, monitorias_done: int, monitorias_total: int, nrcs_total: int, horarios_total: int) -> None:
        return

    def send_start(self, *, total_batches: int, nrcs_total: int, horarios_total: int) -> None:
        return

    def send_batch_done(
        self,
        *,
        batches_done: int,
        batches_total: int,
        enviados_total: int,
        errores_total: int,
        nrcs_total: int,
        horarios_total: int,
    ) -> None:
        return

    def finalize(
        self,
        *,
        nrcs_total: int,
        horarios_total: int,
        enviados_total: int,
        errores_total: int,
        inicio: datetime,
        fin: datetime,
        horarios_file: str | None,
    ) -> None:
        return


def try_create_rich_reporter() -> ProgressReporter | None:
    """Crea un reporter basado en Rich si está disponible.

    No lanza excepción: retorna None si Rich no está instalado.
    """

    try:
        from rich.console import Console
        from rich.layout import Layout
        from rich.live import Live
        from rich.panel import Panel
        from rich.progress import (
            BarColumn,
            MofNCompleteColumn,
            Progress,
            SpinnerColumn,
            TaskProgressColumn,
            TextColumn,
            TimeElapsedColumn,
        )
        from rich.table import Table
    except Exception:
        return None

    class RichProgressReporter:
        class _SummaryView:
            def __init__(self, owner: RichProgressReporter) -> None:
                self._owner = owner

            def __rich__(self):  # type: ignore[no-untyped-def]
                return self._owner._render_summary()

        def __init__(self) -> None:
            self._console = Console()

            self._task_codes: int | None = None
            self._task_materias: int | None = None
            self._task_monitorias: int | None = None
            self._task_send: int | None = None
            self._inicio: datetime | None = None
            self._final_panel = None
            self._code_summaries: list[str] = []

            self._nrcs_total = 0
            self._horarios_total = 0
            self._enviados_total = 0
            self._errores_total = 0

            self._progress = Progress(
                SpinnerColumn(style="cyan"),
                TextColumn("[bold magenta]{task.description}[/bold magenta]"),
                BarColumn(bar_width=25, complete_style="green", finished_style="bright_green"),
                TaskProgressColumn(),
                MofNCompleteColumn(),
                TimeElapsedColumn(),
                TextColumn("[dim]{task.fields[detail]}[/dim]"),
                console=self._console,
                transient=True,
            )

            self._layout = Layout()
            self._layout.split_row(
                Layout(name="progress"),
                Layout(name="summary", size=44),
            )
            self._layout["progress"].update(self._progress)
            self._summary_view = self._SummaryView(self)
            self._layout["summary"].update(self._summary_view)

            self._live = Live(
                self._layout,
                console=self._console,
                refresh_per_second=8,
                transient=True,
            )

        def __enter__(self) -> Self:
            self._live.start()
            return self

        def __exit__(self, exc_type, exc, tb) -> None:  # type: ignore[no-untyped-def]
            # Vaciar el renderable para que Live no deje rastro al detenerse
            self._live.update("")
            self._live.stop()
            for line in self._code_summaries:
                self._console.print(line)
            if self._final_panel is not None:
                self._console.print(self._final_panel)

        def _fields(self, *, detail: str) -> dict[str, str]:
            return {"detail": detail}

        def _set_totals(
            self,
            *,
            nrcs_total: int | None = None,
            horarios_total: int | None = None,
            enviados_total: int | None = None,
            errores_total: int | None = None,
        ) -> None:
            if nrcs_total is not None:
                self._nrcs_total = nrcs_total
            if horarios_total is not None:
                self._horarios_total = horarios_total
            if enviados_total is not None:
                self._enviados_total = enviados_total
            if errores_total is not None:
                self._errores_total = errores_total

        def _render_summary(self):  # type: ignore[no-untyped-def]
            inicio = self._inicio
            now = datetime.now()
            duracion = (now - inicio).total_seconds() if inicio else 0.0

            table = Table(show_header=False, box=None, padding=(0, 1))
            table.add_column("Campo", style="bold cyan")
            table.add_column("Valor", style="bold white", justify="right")

            table.add_row("NRCs", f"[green]{self._nrcs_total}[/green]")
            table.add_row("Horarios", f"[yellow]{self._horarios_total}[/yellow]")
            table.add_row("Enviados", f"[blue]{self._enviados_total}[/blue]")
            table.add_row(
                "Errores",
                f"[red]{self._errores_total}[/red]" if self._errores_total > 0 else f"[green]{self._errores_total}[/green]",
            )
            table.add_row("Inicio", f"[dim]{inicio.isoformat() if inicio else '-'}[/dim]")
            table.add_row("Ahora", f"[dim]{now.isoformat()}[/dim]")
            table.add_row("Duración", f"[magenta]{self._fmt_seconds(duracion)}[/magenta]")

            return Panel(
                table,
                title="[bold magenta]Estado[/bold magenta]",
                border_style="cyan",
                expand=False,
            )

        @staticmethod
        def _fmt_seconds(seconds: float) -> str:
            if seconds < 60:
                return f"{seconds:.4f}s"
            minutes = int(seconds // 60)
            rem = seconds - (minutes * 60)
            return f"{minutes}m {rem:.4f}s"

        def codes_start(self, *, total_codigos: int) -> None:
            if self._inicio is None:
                self._inicio = datetime.now()
            if self._task_codes is None:
                self._task_codes = self._progress.add_task(
                    "Códigos",
                    total=max(total_codigos, 1),
                    **self._fields(detail=""),
                )
            else:
                self._progress.update(self._task_codes, total=max(total_codigos, 1), completed=0)

            self._set_totals(nrcs_total=0, horarios_total=0, enviados_total=0, errores_total=0)

        def code_start(self, *, codigo: str, index: int, total: int) -> None:
            if self._task_codes is None:
                self.codes_start(total_codigos=total)

            assert self._task_codes is not None
            self._progress.update(
                self._task_codes,
                description="Códigos",
                **self._fields(detail=f"Actual: {codigo} ({index}/{total})"),
            )

            if self._task_materias is None:
                self._task_materias = self._progress.add_task(
                    f"Materias {codigo}",
                    total=1,
                    **self._fields(detail=""),
                )
            else:
                self._progress.update(
                    self._task_materias,
                    description=f"Materias {codigo}",
                    total=1,
                    completed=0,
                    **self._fields(detail=""),
                )

        def code_set_total_materias(self, *, codigo: str, total_materias: int) -> None:
            if self._task_materias is None:
                return
            self._progress.update(self._task_materias, total=max(total_materias, 1), completed=0)

        def code_materia_done(
            self,
            *,
            codigo: str,
            materias_done: int,
            materias_total: int,
            nrcs_total: int,
            horarios_total: int,
            elapsed_seconds: float,
            current_nrc: str | None,
        ) -> None:
            if self._task_materias is None:
                return

            detail = f"Tiempo: {self._fmt_seconds(elapsed_seconds)}"
            if current_nrc:
                detail = f"{detail} | NRC: {current_nrc}"

            self._progress.update(
                self._task_materias,
                description=f"Materias {codigo}",
                total=max(materias_total, 1),
                completed=materias_done,
                **self._fields(detail=detail),
            )

            self._set_totals(nrcs_total=nrcs_total, horarios_total=horarios_total)

            if self._task_codes is not None:
                self._progress.update(self._task_codes, **self._fields(detail=f"Actual: {codigo}"))

        def code_done(
            self,
            *,
            codigo: str,
            index: int,
            total: int,
            nrcs_total: int,
            horarios_total: int,
            elapsed_seconds: float,
            materias_con_horario: int,
            materias_total: int,
        ) -> None:
            if self._task_codes is None:
                return
            self._progress.update(
                self._task_codes,
                completed=index,
                total=max(total, 1),
                **self._fields(detail=f"Último: {codigo} ({index}/{total}) en {self._fmt_seconds(elapsed_seconds)}"),
            )

            self._set_totals(nrcs_total=nrcs_total, horarios_total=horarios_total)

            # Línea persistente por código (se imprime al final)
            self._code_summaries.append(
                f"[bold cyan]Código {codigo}:[/bold cyan] "
                f"[green]{materias_con_horario}[/green]/[white]{materias_total}[/white] materias con horarios "
                f"en [yellow]{self._fmt_seconds(elapsed_seconds)}[/yellow]"
            )

        def monitorias_start(self, *, total_monitorias: int) -> None:
            if self._task_monitorias is None:
                self._task_monitorias = self._progress.add_task(
                    "Monitorías",
                    total=max(total_monitorias, 1),
                    **self._fields(detail=""),
                )
            else:
                self._progress.update(self._task_monitorias, total=max(total_monitorias, 1), completed=0)

        def monitoria_done(self, *, monitorias_done: int, monitorias_total: int, nrcs_total: int, horarios_total: int) -> None:
            if self._task_monitorias is None:
                return
            self._progress.update(
                self._task_monitorias,
                total=max(monitorias_total, 1),
                completed=monitorias_done,
                **self._fields(detail=""),
            )

            self._set_totals(nrcs_total=nrcs_total, horarios_total=horarios_total)

        def send_start(self, *, total_batches: int, nrcs_total: int, horarios_total: int) -> None:
            if self._task_send is None:
                self._task_send = self._progress.add_task(
                    "Envío a API",
                    total=max(total_batches, 1),
                    **self._fields(detail=""),
                )
            else:
                self._progress.update(
                    self._task_send,
                    total=max(total_batches, 1),
                    completed=0,
                    **self._fields(detail=""),
                )

            self._set_totals(nrcs_total=nrcs_total, horarios_total=horarios_total)

        def send_batch_done(
            self,
            *,
            batches_done: int,
            batches_total: int,
            enviados_total: int,
            errores_total: int,
            nrcs_total: int,
            horarios_total: int,
        ) -> None:
            if self._task_send is None:
                return
            self._progress.update(
                self._task_send,
                total=max(batches_total, 1),
                completed=batches_done,
                **self._fields(detail=f"Enviados: {enviados_total} | Errores: {errores_total}"),
            )

            self._set_totals(
                nrcs_total=nrcs_total,
                horarios_total=horarios_total,
                enviados_total=enviados_total,
                errores_total=errores_total,
            )

        def finalize(
            self,
            *,
            nrcs_total: int,
            horarios_total: int,
            enviados_total: int,
            errores_total: int,
            inicio: datetime,
            fin: datetime,
            horarios_file: str | None,
        ) -> None:
            self._set_totals(
                nrcs_total=nrcs_total,
                horarios_total=horarios_total,
                enviados_total=enviados_total,
                errores_total=errores_total,
            )

            elapsed = (fin - inicio).total_seconds()

            table = Table(show_header=False, box=None, padding=(0, 2))
            table.add_column("Campo", style="bold cyan")
            table.add_column("Valor", style="bold white")

            table.add_row("NRCs scrapeados", f"[green]{nrcs_total}[/green]")
            table.add_row("Horarios generados", f"[yellow]{horarios_total}[/yellow]")
            table.add_row("Enviados", f"[blue]{enviados_total}[/blue]")
            table.add_row(
                "Errores",
                f"[red]{errores_total}[/red]" if errores_total > 0 else f"[green]{errores_total}[/green]",
            )
            table.add_row("Inicio", f"[dim]{inicio.isoformat()}[/dim]")
            table.add_row("Fin", f"[dim]{fin.isoformat()}[/dim]")
            table.add_row("Duración", f"[magenta]{self._fmt_seconds(elapsed)}[/magenta]")
            table.add_row(
                "Archivo horarios",
                f"[dim]{horarios_file or '-'}[/dim]",
            )

            self._final_panel = Panel(
                table,
                title="[bold magenta]Resumen de Ejecución[/bold magenta]",
                border_style="cyan",
                expand=False,
            )

    return RichProgressReporter()
