#!/bin/bash
set -e

# Cambiar al directorio raíz del proyecto
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

# cargar variables de entorno desde .env si existe
if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

# Configuraciones por defecto
API_URL="${API_URL:-http://localhost:8000/api/v1}"
CODIGOS="${CODIGOS:-ALL}"
BATCH_SIZE="${BATCH_SIZE:-500}"
OUTPUT_DIR="${OUTPUT_DIR:-}"

# Validar API key solo si no es modo consulta NRC
if [ -z "$NRC" ] && [ -z "$SCRAPPER_API_KEY" ]; then
    echo "Error: SCRAPPER_API_KEY no está configurada"
    echo "Usa: export SCRAPPER_API_KEY=tu_key"
    echo "O usa: NRC=12345 ./run_scrapper.sh (modo consulta)"
    exit 1
fi

echo "=========================================="
echo "DispoUn Scrapper Adapter"
echo "=========================================="
echo "API URL: $API_URL"

if [ -n "$NRC" ]; then
    echo "Modo: Consulta NRC $NRC"
else
    echo "Códigos: $CODIGOS"
    echo "Batch Size: $BATCH_SIZE"
fi

echo "=========================================="

# Activar venv
# Construir comando según modo
if [ -n "$NRC" ]; then
    # Modo consulta NRC individual
    CMD=(uv run dispoun-scrapper nrc "$NRC" --verbose)
    if [ -n "$OUTPUT_DIR" ]; then
        CMD+=(--output-dir "$OUTPUT_DIR")
    fi
    "${CMD[@]}"
else
    # Modo scrapper normal con códigos
    # Expandir CODIGOS sin comillas para que bash lo separe en múltiples argumentos
    CMD=(uv run dispoun-scrapper run $CODIGOS --api-url "$API_URL" --api-key "$SCRAPPER_API_KEY" --batch-size "$BATCH_SIZE" --verbose)
    if [ -n "$OUTPUT_DIR" ]; then
        CMD+=(--output-dir "$OUTPUT_DIR")
    fi
    "${CMD[@]}"
fi

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo "✅ Scrapper ejecutado exitosamente"
else
    echo "❌ Scrapper falló con código $EXIT_CODE"
fi

exit $EXIT_CODE
