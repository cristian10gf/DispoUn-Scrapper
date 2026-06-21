# DispoUn Scrapper

Módulo para scraping de datos del sistema de registro de la Universidad Nacional (SIA-UN).

## Instalación

### Con uv (recomendado)

```bash
uv sync                   # dependencias base
uv sync --extra dev       # + ruff / pytest
uv sync --extra ui        # + Streamlit
uv run dispoun-scrapper --help
```

### Como herramienta global

```bash
uv tool install "dispoun-scrapper @ git+https://github.com/cristian10gf/DispoUn-Scrapper.git@v1.1.7"
dispoun-scrapper --help
```

### Ejecutable (.exe) — sin Python

Descarga `dispoun-scrapper.exe` desde [Releases](https://github.com/cristian10gf/DispoUn-Scrapper/releases) y ejecútalo directamente.

## Estructura

```
src/dispoun_scrapper/
├── cli.py          # entrypoint: agrega run, ls, compare, watch + comando ui
├── core/           # llamados HTTP al SIA/SARA (sia.py, sara.py, params.py, constants.py)
├── shared/         # tipos y validaciones compartidos
│   ├── models.py       # HorarioMateria, HorarioSimple, RunStats, tipos Pydantic
│   ├── validators.py   # validate_periodo/conjunto/materia (callbacks Typer)
│   └── dia_converter.py
├── run/            # scrapper
│   ├── adapter.py      # ScrapperAdapter — orquestador
│   ├── api_client.py   # APIClient HTTP con reintentos
│   ├── config.py       # ScrapperConfig, FileConfig
│   ├── transformer.py  # DataTransformer — parseo y normalización
│   └── cli.py          # comandos: run, nrc
├── ls/             # listado de materias y códigos
│   └── cli.py          # comandos: ls [CODIGO]
├── compare/        # análisis de horarios
│   ├── models.py       # VirtualClase, NrcVirtual, TendenciaPeriodo
│   ├── periods.py      # semestres_atras()
│   ├── service.py      # lógica de análisis (cache-aware, get_horarios_full, calcular_rangos_nrc)
│   └── cli.py          # comandos: virtuales-grupo, virtuales-materia, tendencia, free
├── watch/          # monitoreo en tiempo real
│   └── cli.py          # comandos: free, ocultos
├── infra/          # infraestructura transversal
│   ├── logging_utils.py
│   ├── paths.py        # rutas XDG
│   ├── progress.py     # Rich progress reporter
│   ├── settings.py     # carga de config JSON, apply_overrides
│   └── tables.py       # print_table() con Rich
└── ui/             # Streamlit (extra ui)
```

## Comandos CLI

### `ls` — listar materias y códigos

```bash
# Ver todos los códigos disponibles (tabla de 6 columnas)
uv run dispoun-scrapper ls

# Ver materias, NRCs, profesor más común y modalidad de un código
uv run dispoun-scrapper ls IST
uv run dispoun-scrapper ls IST --periodo 202530
uv run dispoun-scrapper ls IST --nivel PG
```

### `run` — scraping de horarios

```bash
# Scrapear códigos específicos (sin enviar a API)
uv run dispoun-scrapper run IST MAT FIS

# Scrapear todo y enviar
uv run dispoun-scrapper run ALL --send --api-key $SCRAPPER_API_KEY

# Scrapear con monitorías adicionales
uv run dispoun-scrapper run IST --monitorias

# Scrape dedicado de monitorías (tabla: materia, monitor, profesor, salón, día, horario)
uv run dispoun-scrapper run monitorias
uv run dispoun-scrapper run monitorias --no-save   # solo mostrar, sin guardar JSON

# Consultar un NRC individual (sin API key)
uv run dispoun-scrapper run nrc 12345
```

Opciones comunes: `--periodo`, `--nivel`, `--verbose`, `--output-dir`, `--config`.

### `compare` — análisis de horarios

No requiere `--api-key`. Reutiliza un run local reciente si coincide en periodo/nivel y no supera `--max-age` horas; si no, hace scrape en caliente.

```bash
# Clases virtuales de todo el grupo IST
uv run dispoun-scrapper compare virtuales-grupo IST

# NRCs con clases virtuales de una materia
uv run dispoun-scrapper compare virtuales-materia ADM11003

# Tendencia de días/modalidad/profesores en los últimos N semestres
uv run dispoun-scrapper compare tendencia ADM11003 --semestres 4
uv run dispoun-scrapper compare tendencia ADM11003 --nombre "Contabilidad Financiera" --semestres 4

# Mapa visual de rangos NRC (requiere run ALL; cache de 1 semana)
uv run dispoun-scrapper compare free
uv run dispoun-scrapper compare free --gap 500       # solo huecos > 500 NRCs
uv run dispoun-scrapper compare free --force-scrape  # forzar nuevo run ALL

# Forzar scrape ignorando cache local
uv run dispoun-scrapper compare virtuales-grupo IST --force-scrape

# Salida JSON
uv run dispoun-scrapper compare virtuales-grupo IST --json
```

`compare free` muestra un bitmap horizontal (`█` usado / `░` libre) al ancho del terminal y una tabla con los rangos numéricos. Requiere un run ALL previo (o lo ejecuta automáticamente). Cache de 168 h (1 semana) por defecto.

### `watch` — monitoreo en tiempo real

Consulta el SIA directamente y actualiza la pantalla en vivo. Ctrl+C para salir.

```bash
# Monitorear cupos de un NRC (polling cada 1.5 s)
uv run dispoun-scrapper watch free 12345
uv run dispoun-scrapper watch free 12345 --timeout 3.0
uv run dispoun-scrapper watch free 12345 --periodo 202530
```

`watch free` muestra: nombre de la materia, profesor, horario compacto, cupos en color
(verde >10, amarillo <10, rojo ≤2), delta del último poll y tiempo transcurrido.

```bash
# Detectar NRCs ocultos/nuevos en el rango de un grupo (requiere run ALL)
uv run dispoun-scrapper watch ocultos IST
uv run dispoun-scrapper watch ocultos IST --expand 100   # explorar ±100 NRCs extra
uv run dispoun-scrapper watch ocultos IST --max-gap 15   # escanear huecos de hasta 15 NRCs
uv run dispoun-scrapper watch ocultos IST --force-scrape
```

`watch ocultos` expande el rango conocido del grupo ±50 NRCs, identifica los huecos numéricos
y consulta NRC por NRC (2 s de delay) los huecos de menos de 10 entradas, reportando
cualquier NRC activo que no estaba en el dataset.

### `ui` — interfaz Streamlit

```bash
uv run dispoun-scrapper ui
uv run dispoun-scrapper ui --data-file ~/.local/state/dispoun-scrapper/runs/.../horarios_*.json
```

Incluye gráficas de franja horaria, duración de clases, cupos por materia y bloque,
rankings de materias/grupos, etiqueta de NRCs virtuales y búsqueda con sugerencias reactivas.

## Variables de entorno

```bash
SCRAPPER_API_KEY="tu_api_key"          # requerida solo con --send
API_URL="http://localhost:8000/api/v1" # opcional
SCRAPPER_PERIODO="202610"              # opcional (se detecta por fecha)
SCRAPPER_NIVEL="PR"                    # PR | PG | EC
```

## Configuración por archivo JSON

```bash
cp config/scrapper_config.example.json config/mi_config.json
uv run dispoun-scrapper run ALL --config config/mi_config.json
```

Campos soportados en el JSON:

| Campo | Tipo | Default | Descripción |
| --- | --- | --- | --- |
| `api_url` | string | — | URL base de la API |
| `api_key` | string | — | API key |
| `codigos_materias` | list[str] | `null` | Códigos a scrapear |
| `nrc_individual` | int | `null` | NRC individual |
| `batch_size` | int | `500` | Tamaño de lote |
| `timeout` | int | `300` | Timeout HTTP en segundos |
| `max_retries` | int | `3` | Reintentos automáticos |
| `scrape_monitorias` | bool | `false` | Incluir monitorías |
| `send_to_api` | bool | `false` | Enviar a la API |
| `save_local` | bool | `true` | Guardar archivos localmente |
| `output_dir` | string | XDG state dir | Directorio de salida |
| `datos_periodo` | string | auto | Periodo académico `AAAA10/20/30` |
| `datos_nivel` | string | `"PR"` | Nivel académico |

## Salidas

Los archivos se guardan en `~/.local/state/dispoun-scrapper/runs/<run_id>/`:

- `horarios_YYYYMMDD_HHMMSS.json` — horarios scrapeados
- `stats_YYYYMMDD_HHMMSS.json` — estadísticas del run
- `run.log` — log completo

## Uso programático

```python
from dispoun_scrapper.run import ScrapperAdapter, ScrapperConfig

config = ScrapperConfig(
    api_url="http://localhost:8000/api/v1",
    api_key="tu_api_key",
    codigos_materias=["IST", "MAT"],
)
stats = ScrapperAdapter(config).run()
```

```python
from dispoun_scrapper.core import getnrcinfo, getmateriasinfo, URL_NRCINFO, V2_NRCINFO

nrc_data = getnrcinfo("12345", URL_NRCINFO)
materias = getmateriasinfo("IST", V2_NRCINFO)
```

## Desarrollo

```bash
uv run ruff check .
uv run pytest -q
```

CI (GitHub Actions) corre `ruff` + `pytest` en cada push. Los releases (tags `v*`) generan automáticamente un `.exe` via PyInstaller y lo publican en GitHub Releases.
