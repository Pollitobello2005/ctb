#!/bin/bash
# =======================================================
# setup_env.sh — Setup inicial del servidor
# =======================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=========================================="
echo "  Setup Inicial — Bot Científico"
echo "=========================================="

# 1. Crear directorios de datos compartidos
echo "📁 Creando directorios compartidos..."
mkdir -p "$PROJECT_DIR/shared/input"
mkdir -p "$PROJECT_DIR/shared/output"
mkdir -p "$PROJECT_DIR/shared/models"
mkdir -p "$PROJECT_DIR/shared/logs"

# 2. Crear .gitkeep para mantener directorios en Git
touch "$PROJECT_DIR/shared/input/.gitkeep"
touch "$PROJECT_DIR/shared/output/.gitkeep"
touch "$PROJECT_DIR/shared/models/.gitkeep"
touch "$PROJECT_DIR/shared/logs/.gitkeep"

# 3. Copiar .env.example si no existe .env
if [ ! -f "$PROJECT_DIR/.env" ]; then
    echo "📋 Copiando .env.example → .env"
    cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
    echo "⚠️  EDITA .env con tus valores reales (token de Telegram, etc.)"
else
    echo "✅ .env ya existe"
fi

# 4. Verificar Docker
echo "🐳 Verificando Docker..."
docker --version || { echo "❌ Docker no instalado"; exit 1; }
docker compose version || { echo "❌ Docker Compose no disponible"; exit 1; }

# 5. Verificar GPU (opcional)
echo "🎮 Verificando GPU (opcional)..."
bash "$SCRIPT_DIR/test_gpu.sh" || echo "⚠️  GPU no detectada. Los procesadores CPU-only funcionarán."

echo ""
echo "=========================================="
echo "  ✅ Setup completo"
echo "=========================================="
echo ""
echo "Próximos pasos:"
echo "  1. Edita .env con tu token de Telegram"
echo "  2. Ejecuta: bash scripts/build_all.sh"
echo "  3. Ejecuta: docker compose up -d"
echo "  4. Entrena Rasa: docker compose exec rasa-server rasa train"
