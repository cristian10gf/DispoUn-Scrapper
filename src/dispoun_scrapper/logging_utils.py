from __future__ import annotations

import logging
from pathlib import Path


def configure_logging(*, verbose: bool, log_file: Path | None = None) -> None:
    """Configura logging.

    - Consola: por defecto solo WARNING+ (salida limpia para UX).
    - --verbose: muestra INFO/DEBUG.
    - Archivo run.log (si se pasa): siempre guarda INFO+ para debugging posterior.
    """

    root_level = logging.DEBUG if verbose else logging.INFO

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.DEBUG if verbose else logging.WARNING)

    handlers: list[logging.Handler] = [stream_handler]

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        handlers.append(file_handler)

    logging.basicConfig(
        level=root_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers,
        force=True,
    )

    # Silenciar chatter de dependencias por defecto (se puede ver con --verbose)
    if not verbose:
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)

