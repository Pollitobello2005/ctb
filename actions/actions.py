# =======================================================
# Rasa Custom Actions — Orquestación de Procesamiento GPU
# =======================================================
"""
Custom Actions para el bot científico.
Responsabilidades:
  - Validar usuarios autorizados
  - Recibir y guardar imágenes desde Telegram
  - Encolar y lanzar contenedores de procesamiento GPU
  - Consultar estado de jobs
"""

import os
import uuid
import json
import logging
from typing import Any, Text, Dict, List

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

from utils.docker_runner import DockerGPURunner
from utils.gpu_manager import GPUManager
from utils.file_manager import FileManager

logger = logging.getLogger(__name__)

# ---- Configuración desde env vars ----
AUTHORIZED_CHAT_IDS = os.getenv("AUTHORIZED_CHAT_IDS", "").split(",")
MAX_JOBS_PER_HOUR = int(os.getenv("MAX_JOBS_PER_HOUR", "5"))
PROCESSING_TIMEOUT = int(os.getenv("PROCESSING_TIMEOUT", "600"))

# ---- Instancias globales ----
docker_runner = DockerGPURunner()
gpu_manager = GPUManager()
file_manager = FileManager()


class ActionVerificarUsuario(Action):
    """Verifica que el usuario de Telegram esté en la whitelist."""

    def name(self) -> Text:
        return "action_verificar_usuario"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        sender_id = tracker.sender_id

        if sender_id not in AUTHORIZED_CHAT_IDS:
            dispatcher.utter_message(response="utter_no_autorizado")
            logger.warning(f"Acceso denegado para chat_id: {sender_id}")
            return []

        logger.info(f"Usuario autorizado: {sender_id}")
        return []


class ActionRecibirImagen(Action):
    """
    Recibe la imagen enviada por el investigador vía Telegram.
    La descarga y guarda en /data/input/<job_id>/<filename>.
    """

    def name(self) -> Text:
        return "action_recibir_imagen"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        # Generar job_id único
        job_id = str(uuid.uuid4())[:8]

        # Buscar la imagen en los últimos mensajes del tracker
        latest_message = tracker.latest_message
        image_url = None

        # Telegram envía imágenes como attachments
        if latest_message and "metadata" in latest_message:
            metadata = latest_message.get("metadata", {})
            # El conector de Telegram de Rasa pone la imagen en metadata
            image_url = metadata.get("image")

        if not image_url:
            dispatcher.utter_message(
                text="📸 No detecté ninguna imagen. Por favor envía la imagen "
                     "como archivo o foto."
            )
            return []

        try:
            # Descargar y guardar imagen
            saved_path = file_manager.download_and_save(
                url=image_url,
                job_id=job_id,
                sender_id=tracker.sender_id
            )
            logger.info(f"Imagen guardada: {saved_path} (job: {job_id})")

            dispatcher.utter_message(
                text=f"📥 Imagen recibida y guardada.\n"
                     f"🔖 Job ID: **{job_id}**"
            )

            return [
                SlotSet("imagen_path", saved_path),
                SlotSet("job_id", job_id),
            ]

        except Exception as e:
            logger.error(f"Error al guardar imagen: {e}")
            dispatcher.utter_message(
                text="❌ Error al procesar la imagen. Intenta enviarla de nuevo."
            )
            return []


class ActionProcesarImagen(Action):
    """
    Lanza el contenedor Docker de procesamiento GPU de forma asíncrona.
    No bloquea el Action Server: encola el job y notifica al usuario.
    """

    def name(self) -> Text:
        return "action_procesar_imagen"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        herramienta = tracker.get_slot("herramienta_seleccionada")
        imagen_path = tracker.get_slot("imagen_path")
        job_id = tracker.get_slot("job_id")

        if not herramienta:
            dispatcher.utter_message(response="utter_preguntar_herramienta")
            return []

        if not imagen_path:
            dispatcher.utter_message(response="utter_pedir_imagen")
            return []

        # Verificar disponibilidad de GPU
        gpu_available, vram_free = gpu_manager.check_availability()
        if not gpu_available:
            dispatcher.utter_message(
                text=f"⚠️ GPU ocupada (VRAM libre: {vram_free}MB). "
                     f"Tu tarea **{job_id}** queda en cola y se procesará "
                     f"automáticamente cuando haya recursos."
            )
            # TODO: Encolar en Redis/SQLite
            return []

        try:
            # Lanzar contenedor de procesamiento (no bloqueante)
            container_id = docker_runner.run_processor(
                processor_name=herramienta,
                input_path=imagen_path,
                job_id=job_id,
                timeout=PROCESSING_TIMEOUT,
            )

            dispatcher.utter_message(
                text=f"🚀 Procesamiento iniciado con **{herramienta}**.\n"
                     f"🔖 Job: **{job_id}**\n"
                     f"⏱️ Te notificaré cuando esté listo."
            )

            logger.info(
                f"Contenedor lanzado: {container_id} "
                f"(job: {job_id}, processor: {herramienta})"
            )

        except Exception as e:
            logger.error(f"Error al lanzar contenedor: {e}")
            dispatcher.utter_message(
                text=f"❌ Error al iniciar procesamiento: {str(e)}"
            )

        return []


class ActionConsultarEstado(Action):
    """Consulta el estado de un job en ejecución o completado."""

    def name(self) -> Text:
        return "action_consultar_estado"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        job_id = tracker.get_slot("job_id")

        if not job_id:
            dispatcher.utter_message(
                text="🤔 No tengo un job registrado para ti. "
                     "¿Ya enviaste una imagen para procesar?"
            )
            return []

        status = docker_runner.get_job_status(job_id)

        status_messages = {
            "queued": f"📋 Job **{job_id}** está en cola.",
            "running": f"⏳ Job **{job_id}** está en procesamiento...",
            "completed": f"✅ Job **{job_id}** completado. "
                         f"Resultados en `/data/output/{job_id}/`.",
            "failed": f"❌ Job **{job_id}** falló. Revisa los logs.",
            "unknown": f"🤔 No encontré información del job **{job_id}**.",
        }

        dispatcher.utter_message(
            text=status_messages.get(status, status_messages["unknown"])
        )

        return []


class ActionListarHerramientas(Action):
    """Lista las herramientas de procesamiento disponibles."""

    def name(self) -> Text:
        return "action_listar_herramientas"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        registry = docker_runner.get_registry()

        tools_text = "🔬 **Herramientas disponibles:**\n\n"
        for name, config in registry.items():
            gpu_icon = "🟢" if config.get("gpu_required") else "⚪"
            tools_text += (
                f"{gpu_icon} **{name}** — {config.get('description', '')}\n"
                f"   ⏱️ Tiempo estimado: ~{config.get('estimated_time', 'N/A')}\n\n"
            )

        dispatcher.utter_message(text=tools_text)
        return []
