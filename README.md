# 🕷️ Módulo Scrapper - DispoUn API

Módulo para scraping de datos del sistema de registro de la Universidad Nacional (SIA-UN).

## 📦 Instalación

```bash
# uv (recomendado)
uv sync

# (Opcional) Herramientas de dev (ruff/pytest)
uv sync --extra dev

# Ejecutar sin activar venv
uv run dispoun-scrapper --help
```

## 📁 Estructura

```
src/
├── dispoun_scrapper/        # Paquete principal (tool)
│   ├── cli.py               # CLI (Typer) -> dispoun-scrapper
│   ├── adapters/            # ScrapperAdapter, APIClient, DataTransformer
│   ├── core/                # Scraping (SIA/SARA)
│   ├── utils/               # Utilidades (días, etc.)
│   └── ui/                  # UI Streamlit (opcional)
└── scrapper/                # Shim de compatibilidad (python -m scrapper)
```

## 🚀 Uso

### CLI (Línea de Comandos)

```bash
# Ejecutar CLI (recomendado)
uv run dispoun-scrapper --help

# Ver códigos de materias disponibles
uv run dispoun-scrapper list-codigos

# Scrapear códigos específicos
uv run dispoun-scrapper run IST MAT FIS --api-key TU_API_KEY

# Scrapear TODO
uv run dispoun-scrapper run ALL --api-key TU_API_KEY

# Consultar un NRC individual (no requiere API key)
uv run dispoun-scrapper nrc 12345

# Solo guardar localmente (sin enviar a API)
uv run dispoun-scrapper run IST --no-send

# Lanzar interfaz de análisis
uv run dispoun-scrapper ui

# Alternativa: ejecutar como módulo
uv run python -m dispoun_scrapper --help
```

### Scripts Bash

#### `run_scrapper.sh`
Script simple para ejecutar el scrapper:

```bash
# Scrapear códigos específicos
export SCRAPPER_API_KEY="tu_key"
export CODIGOS="IST MAT FIS"
./run_scrapper.sh

# Scrapear TODO
export CODIGOS="ALL"
./run_scrapper.sh

# Consultar NRC (sin API key)
export NRC=12345
./run_scrapper.sh
```

Variables disponibles:
- `SCRAPPER_API_KEY`: API key (requerida excepto modo NRC)
- `CODIGOS`: Códigos a scrapear (default: ALL)
- `NRC`: Consulta de NRC individual
- `API_URL`: URL de la API (default: http://localhost:8000/api/v1)
- `BATCH_SIZE`: Tamaño de lote (default: 500)
- `OUTPUT_DIR`: Directorio de salida (opcional; por defecto usa XDG state dir)

#### `benchmark_scrapper.sh`
Script completo con limpieza de BD y métricas:

```bash
export SCRAPPER_API_KEY="tu_key"
export CODIGOS="IST MAT"
./benchmark_scrapper.sh
```

El benchmark incluye:
1. ✅ Limpieza completa de BD
2. ✅ Ejecución del scrapper con timing
3. ✅ Métricas de BD (conteo de registros)
4. ✅ Resumen detallado de tiempos

Variables adicionales:
- `POSTGRES_CONTAINER`: Nombre del contenedor (default: dispoun-postgres)
- `POSTGRES_USER`: Usuario de BD (default: dispo_user)
- `POSTGRES_DB`: Nombre de BD (default: dispo_db)

### Uso Programático (Módulo Python)

```python
from scrapper import ScrapperAdapter, ScrapperConfig

config = ScrapperConfig(
    api_url="http://localhost:8000/api/v1",
    api_key="tu_api_key",
    codigos_materias=["IST", "MAT", "FIS"],
    batch_size=500
)

adapter = ScrapperAdapter(config)
stats = adapter.run()
```

### Funciones Directas

```python
from scrapper import getnrcinfo, getmateriasinfo, getMonitorias

# Scrapear un NRC específico
nrc_data = getnrcinfo("12345", URL_NRCINFO)

# Scrapear materias por código
materias = getmateriasinfo("IST", URL_CODIGOS)

# Scrapear monitorías
monitorias = getMonitorias(URL_MONITORIAS)
```

## 📝 Comandos CLI

- `dispoun-scrapper list-codigos`: lista códigos disponibles.
- `dispoun-scrapper run CODIGO...`: ejecuta el scrapper (usa `ALL` para todo).
- `dispoun-scrapper nrc NRC`: consulta un NRC (no requiere API key).
- `dispoun-scrapper ui`: lanza la UI (requiere extra `ui`).

## 💡 Ejemplos

### Scrapear códigos específicos

```bash
export SCRAPPER_API_KEY="tu_key"
uv run dispoun-scrapper run IST ICI IIN IME --verbose
```

### Scrapear TODO

```bash
uv run dispoun-scrapper run ALL --api-key $SCRAPPER_API_KEY
```

### Consultar NRC (sin API key)

```bash
uv run dispoun-scrapper nrc 12345
```

### Guardar local sin enviar

```bash
uv run dispoun-scrapper run MAT FIS --no-send
```

### Con archivo de configuración

**1. Crear archivo de configuración:**

```bash
# Copiar el ejemplo
cp config/scrapper_config.example.json config/mi_config.json
```

**2. Editar configuración:**

```json
{
  "api_url": "http://localhost:8000/api/v1",
  "api_key": "tu_api_key_aqui",
  "codigos_materias": ["IST", "MAT"],
  "batch_size": 500,
  "timeout": 300,
  "max_retries": 3,
  "scrape_monitorias": true,
  "send_to_api": true,
  "save_local": true,
  "output_dir": "logs/scrapper_runs"
}
```

**Parámetros disponibles:**

| Campo | Tipo | Default | Descripción |
|-------|------|---------|-------------|
| `api_url` | string | - | URL base de la API |
| `api_key` | string | - | API key para autenticación |
| `codigos_materias` | list[str] | `null` | Códigos a scrapear o `null` |
| `nrc_individual` | int | `null` | NRC individual (modo consulta) |
| `batch_size` | int | `500` | Tamaño de lote para envíos |
| `timeout` | int | `300` | Timeout en segundos |
| `max_retries` | int | `3` | Reintentos automáticos |
| `scrape_monitorias` | bool | `true` | Incluir monitorías |
| `send_to_api` | bool | `true` | Enviar a la API |
| `save_local` | bool | `true` | Guardar archivos localmente |
| `output_dir` | string | `logs/scrapper_runs` | Directorio de salida |

**3. Ejecutar con configuración:**

```bash
# CLI Python
uv run dispoun-scrapper run ALL --config config/mi_config.json

# Makefile
make scrapper-cli ARGS="--config config/mi_config.json"
```

**Ejemplos de configuraciones:**

**Scrapear todo:**
```json
{
  "api_url": "http://localhost:8000/api/v1",
  "api_key": "tu_key",
  "codigos_materias": null,
  "scrape_monitorias": true
}
```

**Solo códigos específicos:**
```json
{
  "api_url": "http://localhost:8000/api/v1",
  "api_key": "tu_key",
  "codigos_materias": ["IST", "ICI", "IIN", "IME", "IEL"]
}
```

**Consulta NRC (no envía a API):**
```json
{
  "nrc_individual": 12345,
  "send_to_api": false,
  "save_local": true
}
```

**Guardar local sin enviar:**
```json
{
  "api_url": "http://localhost:8000/api/v1",
  "api_key": "tu_key",
  "codigos_materias": ["MAT", "FIS"],
  "send_to_api": false,
  "save_local": true
}
```

## 🎯 Componentes

### ScrapperAdapter
Orquestador principal que coordina scraping, transformación y envío.

### DataTransformer
Transforma datos del SIA al formato de la API:
- Parseo de fechas/horas
- Conversión de códigos de día compuestos (TW → Martes+Miércoles)
- Extracción de bloques y salones
- Normalización de datos

### APIClient
Cliente HTTP con reintentos automáticos y rate limiting.

### Funciones Core
- `getnrcinfo()`: Scrapea un NRC específico
- `getmateriasinfo()`: Scrapea materias por código
- `getMonitorias()`: Scrapea monitorías SARA

## 📊 Códigos de Materias

59 códigos disponibles:
```
ADM, ALE, AMB, ARQ, BIO, CAS, CBM, CLI, CLT, CMN, CON, CSO, CSV,
DIG, DIN, DIS, ECA, ECO, EDU, ELP, ENF, EST, ETI, FIL, FIN, FIS,
FRA, GPY, HIS, HUM, IBA, ICI, IDS, IEL, IEN, IGL, IIN, IME, INV,
IST, ITA, LEY, LIN, MAT, MDO, MFC, MUS, ODO, PIN, PML, POL, POR,
PSI, QUI, SCO, SOP, SPB, TCH, GEO
```

## 🔧 Variables de Entorno

```bash
export SCRAPPER_API_KEY="tu_api_key"    # Requerida
export API_URL="http://localhost:8000/api/v1"  # Opcional
export SCRAPPER_PERIODO="202610"  # Opcional (default CLI: 202610)
export SCRAPPER_NIVEL="PR"        # Opcional (default CLI: PR)
```

## 📈 Salidas

### Archivos Generados

Por defecto se guardan en el directorio XDG state (Linux), por ejemplo:

- `~/.local/state/dispoun-scrapper/runs/<run_id>/horarios_YYYYMMDD_HHMMSS.json`
- `~/.local/state/dispoun-scrapper/runs/<run_id>/stats_YYYYMMDD_HHMMSS.json`
- `~/.local/state/dispoun-scrapper/runs/<run_id>/run.log`

Puedes cambiarlo con `--output-dir` (CLI) o `OUTPUT_DIR` (scripts).

### Estadísticas

```json
{
  "total_nrcs_scrapeados": 85,
  "total_horarios_generados": 340,
  "insertados": 280,
  "actualizados": 60,
  "errores": 0
}
```

## 🔐 Seguridad

- ✅ API key requerida (excepto consulta NRC)
- ✅ Timeouts configurados
- ✅ Reintentos automáticos con backoff
- ✅ Rate limiting

## 🐛 Troubleshooting

### API key inválida
```bash
export SCRAPPER_API_KEY="tu_key"
```

### Códigos inválidos
```bash
uv run dispoun-scrapper list-codigos
```

### Error de conexión
```bash
curl http://localhost:8000/api/v1/health
```

---

## 🧪 Desarrollo

```bash
uv sync --extra dev
uv run ruff check .
uv run pytest -q
```

## 🤖 CI

El workflow de GitHub Actions corre `ruff` y `pytest` usando `uv`.

**Versión**: 1.0.0
**Última actualización**: Febrero 11, 2026
