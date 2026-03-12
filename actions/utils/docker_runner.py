# =======================================================
# DockerGPURunner — Lanza contenedores GPU bajo demanda
# =======================================================
"""
Wrapper sobre el Docker SDK de Python (docker-py).
Responsabilidades:
  - Leer el registry de procesadores (registry.yml)
  - Construir el comando docker run con --gpus
  - Lanzar contenedores de forma no-bloqueante (detached)
  - Consultar estado de contenedores por job_id
"""

import os
import json
import logging
import threading
from typing import Optional, Dict, Any, Tuple

import docker
import yaml

logger = logging.getLogger(__name__)

# Paths dentro del HOST (necesarios para montar volúmenes en contenedores hijos)
HOST_SHARED_INPUT = os.getenv("HOST_SHARED_INPUT", "/data/input")
HOST_SHARED_OUTPUT = os.getenv("HOST_SHARED_OUTPUT", "/data/output")
HOST_SHARED_MODELS = os.getenv("HOST_SHARED_MODELS", "/data/models")
REGISTRY_PATH = os.getenv("REGISTRY_PATH", "/app/registry.yml")


class DockerGPURunner:
    """Gestiona el ciclo de vida de contenedores de procesamiento GPU."""

    def __init__(self):
        # Conectar al Docker daemon del host (vía socket montado)
        self.client = docker.from_env()
        self._registry = None
        # Estado de jobs en memoria (para MVP; migrar a Redis/SQLite en prod)
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def get_registry(self) -> Dict[str, Any]:
        """Carga el registry de procesadores desde YAML."""
        if self._registry is None:
            try:
                with open(REGISTRY_PATH, "r") as f:
                    self._registry = yaml.safe_load(f) or {}
                logger.info(
                    f"Registry cargado: {list(self._registry.keys())}"
                )
            except FileNotFoundError:
                logger.error(f"Registry no encontrado: {REGISTRY_PATH}")
                self._registry = {}
        return self._registry

    def run_processor(
        self,
        processor_name: str,
        input_path: str,
        job_id: str,
        params: Optional[Dict] = None,
        timeout: int = 600,
    ) -> str:
        """
        Lanza un contenedor de procesamiento GPU de forma asíncrona.

        Args:
            processor_name: Nombre del procesador (clave en registry.yml)
            input_path: Path al archivo de entrada dentro de /data/input/
            job_id: Identificador único del job
            params: Parámetros adicionales para el procesador
            timeout: Timeout máximo en segundos

        Returns:
            container_id: ID del contenedor lanzado
        """
        registry = self.get_registry()

        if processor_name not in registry:
            raise ValueError(
                f"Procesador '{processor_name}' no encontrado en registry. "
                f"Disponibles: {list(registry.keys())}"
            )

        config = registry[processor_name]
        image_name = config["image"]
        gpu_required = config.get("gpu_required", True)

        # Construir parámetros del procesador
        params_json = json.dumps(params or {})

        # Directorio de salida específico del job
        output_dir = f"/data/output/{job_id}"

        # Configuración de GPU
        device_requests = []
        if gpu_required:
            device_requests = [
                docker.types.DeviceRequest(
                    count=-1,  # Todas las GPUs disponibles
                    capabilities=[["gpu"]],
                )
            ]

        # Volúmenes: montar paths del HOST (no del action-server)
        volumes = {
            HOST_SHARED_INPUT: {"bind": "/data/input", "mode": "ro"},
            HOST_SHARED_OUTPUT: {"bind": "/data/output", "mode": "rw"},
            HOST_SHARED_MODELS: {"bind": "/data/models", "mode": "ro"},
        }

        # Comando del contenedor
        command = [
            "--input", input_path,
            "--output", output_dir,
            "--params", params_json,
        ]

        # Registrar job como 'running'
        self._jobs[job_id] = {
            "status": "running",
            "processor": processor_name,
            "container_id": None,
        }

        # Lanzar contenedor en un thread separado (no-bloqueante)
        thread = threading.Thread(
            target=self._run_container,
            args=(image_name, command, volumes, device_requests, job_id, timeout),
            daemon=True,
        )
        thread.start()

        logger.info(
            f"Job {job_id} encolado: {processor_name} "
            f"(image: {image_name}, gpu: {gpu_required})"
        )

        return job_id

    def _run_container(
        self,
        image: str,
        command: list,
        volumes: dict,
        device_requests: list,
        job_id: str,
        timeout: int,
    ):
        """Ejecuta el contenedor en un thread separado."""
        try:
            logger.info(f"[{job_id}] Lanzando contenedor: {image}")

            container = self.client.containers.run(
                image=image,
                command=command,
                volumes=volumes,
                device_requests=device_requests,
                network_mode="none",       # Sin acceso a red (seguridad)
                remove=True,               # Auto-eliminar al terminar
                detach=False,              # Bloquear ESTE thread (no el main)
                stdout=True,
                stderr=True,
                mem_limit="8g",            # Límite de RAM
                name=f"job-{job_id}",
            )

            # Si llegamos aquí, el contenedor terminó con exit 0
            self._jobs[job_id]["status"] = "completed"
            logger.info(f"[{job_id}] Completado exitosamente")

        except docker.errors.ContainerError as e:
            self._jobs[job_id]["status"] = "failed"
            logger.error(f"[{job_id}] Contenedor falló: {e}")

        except docker.errors.ImageNotFound:
            self._jobs[job_id]["status"] = "failed"
            logger.error(
                f"[{job_id}] Imagen no encontrada: {image}. "
                f"Ejecuta: docker build -t {image} processors/{job_id}/"
            )

        except Exception as e:
            self._jobs[job_id]["status"] = "failed"
            logger.error(f"[{job_id}] Error inesperado: {e}")

    def get_job_status(self, job_id: str) -> str:
        """Retorna el estado de un job."""
        job = self._jobs.get(job_id)
        if not job:
            return "unknown"
        return job["status"]
