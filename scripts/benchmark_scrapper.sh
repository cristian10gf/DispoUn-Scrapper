#!/bin/bash
set -e

# Cargar variables desde .env
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Configuraciones
API_URL="${API_URL:-http://localhost:8000/api/v1}"
CODIGOS="${CODIGOS:-ALL}"
BATCH_SIZE="${BATCH_SIZE:-500}"
OUTPUT_DIR="${OUTPUT_DIR:-}"
CONTAINER_NAME="${POSTGRES_CONTAINER:-dispoun-postgres}"
DB_USER="${POSTGRES_USER:-dispo_user}"
DB_NAME="${POSTGRES_DB:-dispo_db}"

# Validar API key
if [ -z "$NRC" ] && [ -z "$SCRAPPER_API_KEY" ]; then
    echo "❌ Error: SCRAPPER_API_KEY no está configurada"
    echo "Usa: export SCRAPPER_API_KEY=tu_key"
    exit 1
fi

echo "=========================================="
echo "🚀 DispoUn Scrapper - Benchmark Completo"
echo "=========================================="
echo "API URL: $API_URL"
echo "Códigos: $CODIGOS"
echo "Batch Size: $BATCH_SIZE"
echo "Contenedor: $CONTAINER_NAME"
echo "=========================================="

# PASO 1: Limpiar base de datos
echo ""
echo "🧹 PASO 1: Limpiando base de datos..."
CLEAN_START=$(date +%s.%N)

docker exec -i "$CONTAINER_NAME" psql -U "$DB_USER" -d "$DB_NAME" <<-EOSQL
    -- Desactivar triggers temporalmente para evitar conflictos
    SET session_replication_role = replica;

    -- Limpiar en orden de dependencias (FK)
    TRUNCATE TABLE "Horario" RESTART IDENTITY CASCADE;
    TRUNCATE TABLE "Grupo" RESTART IDENTITY CASCADE;
    TRUNCATE TABLE "Materia" RESTART IDENTITY CASCADE;
    TRUNCATE TABLE "Conjunto_Materia" RESTART IDENTITY CASCADE;
    TRUNCATE TABLE "Salon" RESTART IDENTITY CASCADE;
    TRUNCATE TABLE "Bloque" RESTART IDENTITY CASCADE;
    TRUNCATE TABLE "Profesor" RESTART IDENTITY CASCADE;

    -- Reactivar triggers
    SET session_replication_role = DEFAULT;

    -- Verificar limpieza
    SELECT
        'Horario' as tabla, count(*) as registros FROM "Horario"
        UNION ALL
        SELECT 'Grupo', count(*) FROM "Grupo"
        UNION ALL
        SELECT 'Materia', count(*) FROM "Materia"
        UNION ALL
        SELECT 'ConjuntoMateria', count(*) FROM "Conjunto_Materia"
        UNION ALL
        SELECT 'Salon', count(*) FROM "Salon"
        UNION ALL
        SELECT 'Bloque', count(*) FROM "Bloque"
        UNION ALL
        SELECT 'Profesor', count(*) FROM "Profesor";
EOSQL

CLEAN_END=$(date +%s.%N)
CLEAN_DURATION=$(echo "scale=3; $CLEAN_END - $CLEAN_START" | bc)

echo "✅ Base de datos limpiada en ${CLEAN_DURATION}s"
echo ""

# PASO 2: Ejecutar scrapper con timing
echo "🔄 PASO 2: Ejecutando scrapper..."
SCRAPPER_START=$(date +%s.%N)

# Capturar output para parsear tiempos
TEMP_LOG=$(mktemp)

if [ -n "$NRC" ]; then
    # Modo consulta NRC
    CMD=(uv run dispoun-scrapper nrc "$NRC" --verbose)
    if [ -n "$OUTPUT_DIR" ]; then
        CMD+=(--output-dir "$OUTPUT_DIR")
    fi
    "${CMD[@]}" 2>&1 | tee "$TEMP_LOG"
else
    # Modo scrapper completo
    CMD=(uv run dispoun-scrapper run $CODIGOS --api-url "$API_URL" --api-key "$SCRAPPER_API_KEY" --batch-size "$BATCH_SIZE" --verbose)
    if [ -n "$OUTPUT_DIR" ]; then
        CMD+=(--output-dir "$OUTPUT_DIR")
    fi
    "${CMD[@]}" 2>&1 | tee "$TEMP_LOG"
fi

EXIT_CODE=$?
SCRAPPER_END=$(date +%s.%N)
SCRAPPER_DURATION=$(echo "scale=3; $SCRAPPER_END - $SCRAPPER_START" | bc)

# Parsear tiempos del output
API_TIME=$(grep -oP "Scrapper actualizó.*en \K[0-9]+\.[0-9]+" "$TEMP_LOG" | tail -1 || echo "0")
TOTAL_QUERIES=$(grep -c "sqlalchemy.engine.Engine | SELECT\|INSERT\|UPDATE\|DELETE" "$TEMP_LOG" || echo "0")

rm -f "$TEMP_LOG"

# PASO 3: Métricas de base de datos
echo ""
echo "📊 PASO 3: Recopilando métricas de BD..."
DB_QUERY_START=$(date +%s.%N)

docker exec -i "$CONTAINER_NAME" psql -U "$DB_USER" -d "$DB_NAME" <<-EOSQL
    -- Estadísticas de tablas
    SELECT
        'Horario' as tabla, count(*) as registros FROM "Horario"
        UNION ALL
        SELECT 'Grupo', count(*) FROM "Grupo"
        UNION ALL
        SELECT 'Materia', count(*) FROM "Materia"
        UNION ALL
        SELECT 'ConjuntoMateria', count(*) FROM "Conjunto_Materia"
        UNION ALL
        SELECT 'Salon', count(*) FROM "Salon"
        UNION ALL
        SELECT 'Bloque', count(*) FROM "Bloque"
        UNION ALL
        SELECT 'Profesor', count(*) FROM "Profesor";
EOSQL

DB_QUERY_END=$(date +%s.%N)
DB_QUERY_DURATION=$(echo "scale=3; $DB_QUERY_END - $DB_QUERY_START" | bc)

# PASO 4: Resumen final
TOTAL_DURATION=$(echo "scale=3; $SCRAPPER_DURATION + $CLEAN_DURATION + $DB_QUERY_DURATION" | bc)

# Calcular tiempo de DB vs API (estimado)
if [ "$API_TIME" != "0" ]; then
    DB_PROCESSING_TIME=$(echo "scale=3; $API_TIME * 1.0" | bc)
    API_OVERHEAD=$(echo "scale=3; $SCRAPPER_DURATION - $API_TIME" | bc)
else
    DB_PROCESSING_TIME="N/A"
    API_OVERHEAD="N/A"
fi

echo ""
echo "=========================================="
echo "📈 RESUMEN DE TIEMPOS"
echo "=========================================="
printf "%-30s %10s\n" "🧹 Limpieza DB:" "${CLEAN_DURATION}s"
printf "%-30s %10s\n" "🔄 Scrapper (total):" "${SCRAPPER_DURATION}s"
if [ "$API_TIME" != "0" ]; then
    printf "%-30s %10s\n" "   ├─ Procesamiento API:" "${API_TIME}s"
    printf "%-30s %10s\n" "   └─ Overhead (red/parsing):" "${API_OVERHEAD}s"
fi
printf "%-30s %10s\n" "📊 Consultas DB (métricas):" "${DB_QUERY_DURATION}s"
if [ "$TOTAL_QUERIES" != "0" ]; then
    printf "%-30s %10s\n" "🔢 Total queries ejecutadas:" "$TOTAL_QUERIES"
fi
echo "──────────────────────────────────────────"
printf "%-30s %10s\n" "⏱️  TIEMPO TOTAL:" "${TOTAL_DURATION}s"
echo "=========================================="

if [ $EXIT_CODE -eq 0 ]; then
    echo "✅ Scrapper completado exitosamente"
else
    echo "❌ Scrapper falló con código $EXIT_CODE"
fi

exit $EXIT_CODE
