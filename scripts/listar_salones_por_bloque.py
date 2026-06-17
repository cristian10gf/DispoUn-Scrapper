#!/usr/bin/env python3
"""Lista nombres únicos de salones a partir de un JSON de horarios (formato DispoUn scrapper)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def bloque_coincide(nombre_bloque: str | None, letra_bloque: str) -> bool:
    if not nombre_bloque or not str(nombre_bloque).strip():
        return False
    nb = str(nombre_bloque).strip().upper()
    objetivo = letra_bloque.strip().upper()
    prefijo = "BLOQUE "
    if nb.startswith(prefijo):
        sufijo = nb[len(prefijo) :].strip()
        return sufijo == objetivo
    return nb == objetivo


def salones_en_bloque(registros: list[dict], letra_bloque: str) -> list[str]:
    vistos: set[str] = set()
    orden: list[str] = []
    for fila in registros:
        if not bloque_coincide(fila.get("nombre_bloque"), letra_bloque):
            continue
        salon = fila.get("nombre_salon")
        if salon is None:
            continue
        nombre = str(salon).strip()
        if not nombre:
            continue
        if nombre not in vistos:
            vistos.add(nombre)
            orden.append(nombre)
    return sorted(orden, key=str.casefold)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lista salones únicos presentes en el JSON de horarios para un bloque dado."
    )
    parser.add_argument(
        "json_path",
        type=Path,
        help="Ruta al archivo horarios_*.json (lista de registros con nombre_bloque y nombre_salon).",
    )
    parser.add_argument(
        "--bloque",
        "-b",
        default="I",
        help='Letra o código del bloque tras "Bloque " (por defecto: I).',
    )
    args = parser.parse_args()

    path = args.json_path
    if not path.is_file():
        print(f"No existe el archivo: {path}", file=sys.stderr)
        return 1

    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        print("El JSON debe ser una lista de objetos.", file=sys.stderr)
        return 1

    salones = salones_en_bloque(data, args.bloque)
    print(f"Salones en Bloque {args.bloque.upper()} ({len(salones)}):")
    for s in salones:
        print(s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
