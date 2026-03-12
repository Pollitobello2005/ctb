#!/usr/bin/env python3
# =======================================================
# CellPose Processor — Punto de entrada estandarizado
# =======================================================
"""
Interfaz CLI estandarizada para segmentación con CellPose.

Uso:
  python run.py --input /data/input/job123/image.tif \
                --output /data/output/job123/ \
                --params '{"model": "cyto2", "diameter": 30}'
"""

import argparse
import json
import os
import sys
import logging

import numpy as np
from cellpose import models, io
from skimage import io as skio

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="CellPose Segmentation Processor")
    parser.add_argument("--input", required=True, help="Ruta a imagen de entrada")
    parser.add_argument("--output", required=True, help="Directorio de salida")
    parser.add_argument("--params", default="{}", help="JSON con parámetros")
    args = parser.parse_args()

    # Parsear parámetros
    params = json.loads(args.params)
    model_type = params.get("model", "cyto2")
    diameter = params.get("diameter", None)  # None = auto-detect
    channels = params.get("channels", [0, 0])  # grayscale

    logger.info(f"Iniciando CellPose: modelo={model_type}, diámetro={diameter}")
    logger.info(f"Input: {args.input}")
    logger.info(f"Output: {args.output}")

    # Crear directorio de salida
    os.makedirs(args.output, exist_ok=True)

    # Cargar imagen
    logger.info("Cargando imagen...")
    img = skio.imread(args.input)
    logger.info(f"Imagen cargada: shape={img.shape}, dtype={img.dtype}")

    # Inicializar modelo
    logger.info(f"Cargando modelo CellPose: {model_type}")
    model = models.Cellpose(model_type=model_type, gpu=True)

    # Ejecutar segmentación
    logger.info("Ejecutando segmentación...")
    masks, flows, styles, diams = model.eval(
        img,
        diameter=diameter,
        channels=channels,
        flow_threshold=0.4,
        cellprob_threshold=0.0,
    )

    num_cells = len(np.unique(masks)) - 1  # Excluir background (0)
    logger.info(f"Segmentación completada: {num_cells} células detectadas")

    # Guardar resultados
    base_name = os.path.splitext(os.path.basename(args.input))[0]

    # 1. Máscaras como TIFF
    masks_path = os.path.join(args.output, f"{base_name}_masks.tif")
    skio.imsave(masks_path, masks.astype(np.uint16))
    logger.info(f"Máscaras guardadas: {masks_path}")

    # 2. Overlay (imagen + contornos)
    from cellpose import plot
    overlay = plot.mask_overlay(img, masks)
    overlay_path = os.path.join(args.output, f"{base_name}_overlay.png")
    skio.imsave(overlay_path, overlay)
    logger.info(f"Overlay guardado: {overlay_path}")

    # 3. Métricas como JSON
    metrics = {
        "num_cells": int(num_cells),
        "model": model_type,
        "diameter_detected": float(diams) if diams else None,
        "image_shape": list(img.shape),
    }
    metrics_path = os.path.join(args.output, f"{base_name}_metrics.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    logger.info(f"Métricas guardadas: {metrics_path}")

    # Resumen final
    logger.info("=" * 50)
    logger.info(f"✅ COMPLETADO: {num_cells} células en {args.input}")
    logger.info(f"   Resultados en: {args.output}")
    logger.info("=" * 50)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"❌ ERROR: {e}", exc_info=True)
        sys.exit(1)
