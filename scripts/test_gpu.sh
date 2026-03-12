#!/bin/bash
# =======================================================
# test_gpu.sh — Verificar acceso a GPU desde Docker
# =======================================================
set -e

echo "=========================================="
echo "  Test GPU — NVIDIA Container Toolkit"
echo "=========================================="

echo ""
echo "1️⃣  Verificando drivers NVIDIA del host..."
nvidia-smi || { echo "❌ nvidia-smi no disponible. Instalar drivers NVIDIA."; exit 1; }

echo ""
echo "2️⃣  Verificando NVIDIA Container Toolkit..."
docker run --rm --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi || {
    echo "❌ No se pudo acceder a GPU desde Docker."
    echo "   Verificar instalación de nvidia-container-toolkit."
    echo "   Referencia: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html"
    exit 1
}

echo ""
echo "✅ GPU accesible desde Docker. Listo para procesamiento."
