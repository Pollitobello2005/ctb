# =======================================================
# GPUManager — Monitoreo de recursos GPU
# =======================================================
"""
Consulta el estado de la(s) GPU(s) NVIDIA vía nvidia-ml-py3.
Responsabilidades:
  - Consultar VRAM libre/total
  - Decidir si es seguro lanzar un nuevo contenedor
  - Proveer métricas para el bot (informar al usuario)
"""

import logging
from typing import Tuple

logger = logging.getLogger(__name__)

# Umbral mínimo de VRAM libre (MB) para lanzar un job
MIN_VRAM_FREE_MB = 2048  # 2 GB mínimo libre


class GPUManager:
    """Gestiona la disponibilidad de GPU para procesamiento."""

    def __init__(self):
        self._nvml_available = False
        try:
            import pynvml
            pynvml.nvmlInit()
            self._nvml_available = True
            device_count = pynvml.nvmlDeviceGetCount()
            logger.info(f"NVML inicializado: {device_count} GPU(s) detectada(s)")
        except Exception as e:
            logger.warning(
                f"NVML no disponible (posiblemente sin GPU): {e}. "
                f"Se asumirá GPU disponible."
            )

    def check_availability(self, min_vram_mb: int = MIN_VRAM_FREE_MB) -> Tuple[bool, int]:
        """
        Verifica si hay suficiente VRAM libre para procesar.

        Args:
            min_vram_mb: VRAM mínima libre requerida en MB.

        Returns:
            Tuple (disponible: bool, vram_libre_mb: int)
        """
        if not self._nvml_available:
            # Si no hay NVML, asumir que hay GPU disponible (fallback)
            return True, -1

        try:
            import pynvml

            # Revisar GPU 0 (la principal)
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)

            free_mb = mem_info.free // (1024 * 1024)
            total_mb = mem_info.total // (1024 * 1024)
            used_mb = mem_info.used // (1024 * 1024)

            logger.info(
                f"GPU 0: {used_mb}MB / {total_mb}MB usados, "
                f"{free_mb}MB libre"
            )

            if free_mb >= min_vram_mb:
                return True, free_mb
            else:
                logger.warning(
                    f"VRAM insuficiente: {free_mb}MB libre, "
                    f"se requieren {min_vram_mb}MB"
                )
                return False, free_mb

        except Exception as e:
            logger.error(f"Error consultando GPU: {e}")
            # En caso de error, permitir (mejor intentar que fallar silenciosamente)
            return True, -1

    def get_gpu_info(self) -> dict:
        """Retorna info detallada de la GPU para debug/monitoreo."""
        if not self._nvml_available:
            return {"available": False, "reason": "NVML not initialized"}

        try:
            import pynvml

            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            name = pynvml.nvmlDeviceGetName(handle)
            temp = pynvml.nvmlDeviceGetTemperature(
                handle, pynvml.NVML_TEMPERATURE_GPU
            )
            utilization = pynvml.nvmlDeviceGetUtilizationRates(handle)

            return {
                "available": True,
                "name": name if isinstance(name, str) else name.decode(),
                "memory_total_mb": mem_info.total // (1024 * 1024),
                "memory_used_mb": mem_info.used // (1024 * 1024),
                "memory_free_mb": mem_info.free // (1024 * 1024),
                "temperature_c": temp,
                "gpu_utilization_pct": utilization.gpu,
                "memory_utilization_pct": utilization.memory,
            }

        except Exception as e:
            return {"available": False, "reason": str(e)}
