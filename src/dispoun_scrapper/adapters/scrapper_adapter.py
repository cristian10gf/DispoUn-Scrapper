"""Compat: mantener imports antiguos.

Este módulo existía como implementación monolítica. La implementación se
dividió en módulos pequeños en este paquete.
"""

from __future__ import annotations

from .adapter import ScrapperAdapter
from .api_client import APIClient
from .config import ScrapperConfig
from .transformer import DataTransformer

__all__ = ["APIClient", "DataTransformer", "ScrapperAdapter", "ScrapperConfig"]
