# =======================================================
# FileManager — Gestión de archivos de entrada/salida
# =======================================================
"""
Maneja la descarga de imágenes desde Telegram,
validación de formatos, y organización en el filesystem.
"""

import os
import logging
from pathlib import Path
from typing import Optional

import requests
from PIL import Image

logger = logging.getLogger(__name__)

# Formatos de imagen soportados
SUPPORTED_FORMATS = {".tif", ".tiff", ".png", ".jpg", ".jpeg", ".bmp"}

# Tamaño máximo de archivo (100 MB)
MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024

# Directorios base
INPUT_DIR = os.getenv("INPUT_DIR", "/data/input")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/data/output")


class FileManager:
    """Gestiona archivos de entrada/salida para el pipeline científico."""

    def __init__(self):
        os.makedirs(INPUT_DIR, exist_ok=True)
        os.makedirs(OUTPUT_DIR, exist_ok=True)

    def download_and_save(
        self,
        url: str,
        job_id: str,
        sender_id: str,
        filename: Optional[str] = None,
    ) -> str:
        """
        Descarga una imagen desde una URL y la guarda en el directorio de entrada.

        Args:
            url: URL de la imagen (Telegram file URL)
            job_id: ID del job
            sender_id: ID del usuario que envió la imagen
            filename: Nombre de archivo opcional

        Returns:
            Path absoluto al archivo guardado

        Raises:
            ValueError: Si el archivo excede el tamaño máximo o formato no soportado
        """
        # Crear directorio para este job
        job_dir = os.path.join(INPUT_DIR, job_id)
        os.makedirs(job_dir, exist_ok=True)

        # Descargar archivo
        response = requests.get(url, stream=True, timeout=60)
        response.raise_for_status()

        # Verificar tamaño
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) > MAX_FILE_SIZE_BYTES:
            raise ValueError(
                f"Archivo demasiado grande: {int(content_length) / 1024 / 1024:.1f}MB "
                f"(máximo: {MAX_FILE_SIZE_BYTES / 1024 / 1024:.0f}MB)"
            )

        # Determinar nombre de archivo
        if not filename:
            # Intentar extraer del URL o usar genérico
            filename = url.split("/")[-1] if "/" in url else f"image_{job_id}"

        # Asegurar que tiene extensión válida
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_FORMATS:
            # Si no tiene extensión válida, intentar detectar con PIL más tarde
            filename = f"{filename}.tif" if not ext else filename

        filepath = os.path.join(job_dir, filename)

        # Guardar archivo en chunks
        total_size = 0
        with open(filepath, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                total_size += len(chunk)
                if total_size > MAX_FILE_SIZE_BYTES:
                    os.remove(filepath)
                    raise ValueError("Archivo excede tamaño máximo durante descarga")
                f.write(chunk)

        logger.info(
            f"Archivo guardado: {filepath} "
            f"({total_size / 1024:.1f} KB, usuario: {sender_id})"
        )

        # Validar que es una imagen legible
        self._validate_image(filepath)

        return filepath

    def _validate_image(self, filepath: str):
        """Valida que el archivo es una imagen válida."""
        try:
            with Image.open(filepath) as img:
                width, height = img.size
                mode = img.mode
                logger.info(
                    f"Imagen validada: {width}x{height}, "
                    f"modo: {mode}, formato: {img.format}"
                )
        except Exception as e:
            logger.warning(
                f"No se pudo validar imagen con PIL (puede ser formato "
                f"especializado como OME-TIFF): {e}"
            )
            # No lanzar error: algunos formatos científicos no son
            # legibles por PIL pero sí por las herramientas específicas

    def get_output_path(self, job_id: str) -> str:
        """Retorna el directorio de salida para un job."""
        path = os.path.join(OUTPUT_DIR, job_id)
        os.makedirs(path, exist_ok=True)
        return path

    def list_results(self, job_id: str) -> list:
        """Lista los archivos de resultado de un job."""
        output_dir = os.path.join(OUTPUT_DIR, job_id)
        if not os.path.exists(output_dir):
            return []
        return [
            os.path.join(output_dir, f)
            for f in os.listdir(output_dir)
            if os.path.isfile(os.path.join(output_dir, f))
        ]

    def cleanup_old_files(self, max_age_days: int = 7):
        """Elimina archivos más antiguos que max_age_days."""
        import time

        now = time.time()
        cutoff = now - (max_age_days * 86400)

        for base_dir in [INPUT_DIR, OUTPUT_DIR]:
            for root, dirs, files in os.walk(base_dir):
                for f in files:
                    filepath = os.path.join(root, f)
                    if os.path.getmtime(filepath) < cutoff:
                        os.remove(filepath)
                        logger.info(f"Archivo eliminado (antiguo): {filepath}")
