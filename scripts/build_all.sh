#!/bin/bash
# =======================================================
# build_all.sh — Construir todas las imágenes de procesadores
# =======================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PROCESSORS_DIR="$PROJECT_DIR/processors"

echo "=========================================="
echo "  Build All — Procesadores Científicos"
echo "=========================================="

# Iterar sobre cada carpeta en processors/ que tenga Dockerfile
for processor_dir in "$PROCESSORS_DIR"/*/; do
    processor_name=$(basename "$processor_dir")
    
    # Saltar si no es un directorio de procesador (ej: registry.yml)
    if [ ! -f "$processor_dir/Dockerfile" ]; then
        echo "⏭️  Saltando $processor_name (sin Dockerfile)"
        continue
    fi

    image_name="${processor_name}-processor"
    echo ""
    echo "🔨 Construyendo: $image_name"
    echo "   Directorio: $processor_dir"
    
    docker build -t "$image_name" "$processor_dir"
    
    echo "✅ $image_name construida exitosamente"
done

echo ""
echo "=========================================="
echo "  Todas las imágenes construidas"
echo "=========================================="
docker images | grep -E "processor|REPOSITORY"
