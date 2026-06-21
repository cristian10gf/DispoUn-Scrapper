# DispoUn Scrapper

Scraper de horarios del sistema SIA-UN (Universidad Nacional) que envía datos a la DispoUn API.

## Stack
- Python >=3.12, gestor `uv` (no pip/poetry directo)
- CLI con Typer (`dispoun-scrapper`), HTTP con `httpx`, parseo HTML con `beautifulsoup4`+`lxml`
- Pydantic v2 para modelos y validación en la frontera CLI
- UI opcional con Streamlit + pandas (extra `ui`)
- Dev: pytest, ruff, black, isort, pyinstaller (extra `dev`)

## Estructura
```
src/dispoun_scrapper/
├── cli.py                  # entrypoint Typer → agrega sub-CLIs de run/, ls/, compare/, watch/ + comando ui
├── core/                   # llamados HTTP externos: sia.py, sara.py, params.py, constants.py
├── shared/                 # tipos, validaciones y utilidades comunes reutilizables
│   ├── models.py           # HorarioMateria, HorarioSimple, RunStats, NivelAcademico, PeriodoAcademico, etc.
│   ├── validators.py       # validate_periodo/conjunto/materia (callbacks Typer via Pydantic)
│   └── dia_converter.py    # DiaEspanol, expand_dia_compuesto, convert_single_dia
├── run/                    # módulo del scrapper
│   ├── adapter.py          # ScrapperAdapter (orquestador principal)
│   ├── api_client.py       # APIClient (HTTP con reintentos)
│   ├── config.py           # ScrapperConfig, FileConfig (Pydantic)
│   ├── transformer.py      # DataTransformer (parseo y normalización)
│   └── cli.py              # comandos: run, nrc
├── ls/                     # módulo de listado de materias y códigos
│   └── cli.py              # comando: ls [CODIGO] — tabla 6 col o detalle de materias/NRCs
├── compare/                # módulo de análisis de horarios
│   ├── models.py           # VirtualClase, NrcVirtual, TendenciaPeriodo
│   ├── periods.py          # semestres_atras()
│   ├── service.py          # analizar_virtuales_grupo/materia, analizar_tendencia, get_horarios_full, calcular_rangos_nrc
│   └── cli.py              # comandos: virtuales-grupo, virtuales-materia, tendencia, free
├── watch/                  # módulo de monitoreo en tiempo real
│   └── cli.py              # comandos: free (cupos en tiempo real), ocultos (detectar NRCs ocultos)
├── infra/                  # infraestructura transversal
│   ├── logging_utils.py    # configure_logging()
│   ├── paths.py            # default_runs_dir(), default_config_file() (XDG)
│   ├── progress.py         # ProgressReporter, RichProgressReporter
│   ├── settings.py         # load_json_file(), apply_overrides(), env()
│   └── tables.py           # print_table() con Rich
└── ui/                     # Streamlit (analyzers, components, loaders)
src/scrapper/               # shim de compatibilidad para `python -m scrapper`
scripts/                    # scripts sueltos de utilidad
tests/                      # pytest
config/scrapper_config.example.json  # plantilla de configuración
```

## Comandos
```bash
uv sync                      # instalar deps
uv sync --extra dev           # + herramientas dev
uv run dispoun-scrapper --help
uv run ruff check .
uv run pytest -q
```

## Notas
- `dispoun-scrapper run ALL` scrapea todo sin enviar ni monitorias por defecto.
- `dispoun-scrapper run monitorias` scrape dedicado de monitorías (tabla materia+monitor+profesor); guarda JSON enriquecido en el directorio XDG.
- `--send` activa el envío a la API (pide api-key si no está en env); `--monitorias` activa el scraping de monitorias junto con los códigos.
- `--api-key` solo se requiere/solicita cuando se pasa `--send`.
- `run COD1 COD2` para códigos específicos; `nrc NRC` no requiere API key.
- Config por archivo JSON soportada vía `--config` (ver `config/scrapper_config.example.json`).
- Salidas por defecto en directorio XDG state (`~/.local/state/dispoun-scrapper/runs/<run_id>/`): `horarios_*.json`, `stats_*.json`, `run.log`.
- CI (`.github/workflows/ci.yml`) corre `ruff` + `pytest` vía `uv`.
- No usar `[tool.hatch.build.targets.wheel].sources` — los paquetes quedan en la raíz (ver comentario en `pyproject.toml`).
- `--periodo` valida formato `AAAA(10|20|30)` en la CLI; `--nivel` acepta solo `PR`, `PG`, `EC`.
- `DEFAULT_PERIODO` se detecta automáticamente según la fecha del PC: antes del 15 de julio → `AAAA10`; desde el 15 de julio → `AAAA30`.

## Shared (modelos y tipos)

- `shared/models.py`: todos los modelos Pydantic compartidos entre módulos.
- `shared/validators.py`: funciones de validación para Typer (callback pattern).
- `shared/dia_converter.py`: conversión de códigos de día inglés/español.
- `NivelAcademico = Literal["PR","PG","EC"]`, `PeriodoAcademico`, `CodigoConjunto`, `CodigoMateria` definidos aquí.
- `apply_overrides(config, overrides) -> ScrapperConfig`: en `infra/settings.py`.

## Comandos `ls`
Listan información del SIA sin requerir `--api-key`. Scrape en caliente directo al SIA.

```bash
# Listar todos los códigos disponibles (tabla 6 columnas)
dispoun-scrapper ls

# Ver materias, NRCs, profesor más común y modalidad de un código
dispoun-scrapper ls IST
dispoun-scrapper ls IST --periodo 202530 --nivel PG
```

`ls CODIGO` muestra tabla agrupada por código de materia (ej: `IST 1234`) con columnas:
Código, Nombre, Profesor(es), NRCs, Modalidad, Cupos. Modalidad marcada con `(*)` si el código mezcla modalidades.

## Comandos `compare`

No requieren `--api-key`. Reutilizan un run local reciente si coincide en periodo/nivel y no supera `--max-age` horas; si no, scrapean en caliente.

```bash
dispoun-scrapper compare virtuales-grupo IST
dispoun-scrapper compare virtuales-materia ADM11003
dispoun-scrapper compare tendencia ADM11003 --nombre "Contabilidad Financiera" --semestres 4
dispoun-scrapper compare virtuales-grupo IST --force-scrape
dispoun-scrapper compare virtuales-grupo IST --json
```

`compare free` requiere un run ALL (cache 168 h / 1 semana):

```bash
dispoun-scrapper compare free                    # bitmap NRC + tabla de rangos
dispoun-scrapper compare free --gap 500          # huecos mínimos de 500 NRCs
dispoun-scrapper compare free --force-scrape     # forzar nuevo run ALL
```

Muestra bitmap horizontal (`█` en uso / `░` libre) al ancho del terminal y tabla con inicio, fin, tamaño y NRCs de cada segmento.

## Comandos `watch`
Monitorean en tiempo real consultando el SIA directamente.

```bash
# Monitorear cupos de un NRC (Ctrl+C para salir)
dispoun-scrapper watch free 12345
dispoun-scrapper watch free 12345 --timeout 3.0
dispoun-scrapper watch free 12345 --periodo 202530
```

`watch free` muestra: nombre de la materia, profesor, horario compacto `(dia hora_inicio-hora_fin)`,
cupos disponibles en color (verde >10, amarillo <10, rojo ≤2) y el delta respecto al poll anterior (`-- +1`, `-- -2`).

`watch ocultos` detecta NRCs ocultos/nuevos en el espacio numérico de un grupo (requiere run ALL, cache 168 h):

```bash
dispoun-scrapper watch ocultos IST
dispoun-scrapper watch ocultos IST --expand 100   # explorar ±100 NRCs extra en los extremos
dispoun-scrapper watch ocultos IST --max-gap 15   # escanear huecos de hasta 15 NRCs
dispoun-scrapper watch ocultos IST --force-scrape
```

Expande el rango conocido del grupo ±50 NRCs, agrupa huecos numéricos, y consulta NRC por NRC (2 s delay) los huecos de `< max-gap` entradas.

## Flujo de trabajo
- No TDD por defecto: implementar primero la funcionalidad completa y funcional; escribir tests solo cuando se piden explícitamente.
- Los commits no deben incluir coautoría de Claude (sin línea `Co-Authored-By: Claude...`).
