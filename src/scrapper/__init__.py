"""Compatibilidad temporal.

El repo históricamente expuso el módulo importable `scrapper`. La nueva versión
vive en `dispoun_scrapper`. Este paquete reexporta para evitar romper usos.
"""

from __future__ import annotations

from dispoun_scrapper import *  # noqa: F403
