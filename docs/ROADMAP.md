# Roadmap Ejecutivo — Bot Científico Rasa + Telegram + GPU

## Visión General

Un investigador envía una imagen de microscopía al bot de Telegram. **Rasa** clasifica la intención y delega a una **Custom Action** que lanza un contenedor Docker aislado con acceso a GPU, ejecuta el script científico correspondiente y devuelve el resultado procesado al chat.

```mermaid
flowchart LR
    U[👨‍🔬 Investigador] -->|Imagen + Texto| T[Telegram API]
    T --> R[Rasa Server]
    R --> A[Action Server]
    A -->|docker run --gpus| C1[Contenedor CellPose]
    A -->|docker run --gpus| C2[Contenedor StarDist]
    A -->|docker run --gpus| C3[Contenedor DeepCell]
    A -->|docker run --gpus| C4[Contenedor Repo N...]
    C1 & C2 & C3 & C4 -->|Resultado| A
    A -->|Imagen/Métricas| T
    T --> U
```

---

## Fase 1 — Infraestructura Base (Semana 1-2)

**Objetivo:** Tener Docker + NVIDIA Container Toolkit operativo y una estructura de proyecto lista para iterar.

### Hitos

| # | Tarea | Entregable | Criterio de éxito |
|---|-------|-----------|-------------------|
| 1.1 | Instalar NVIDIA drivers + Container Toolkit | Script de instalación | `docker run --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi` muestra la GPU |
| 1.2 | Definir estructura de carpetas del proyecto | Árbol de directorios | Estructura creada y versionada en Git |
| 1.3 | Crear `docker-compose.yml` base | Compose con servicios `rasa`, `action-server`, `duckling` | `docker compose up` levanta los 3 servicios sin errores |
| 1.4 | Configurar volúmenes persistentes | Mounts para imágenes de entrada, salida, modelos y logs | Archivos sobreviven a `docker compose down` |
| 1.5 | Crear red interna Docker | Red `bot-network` | Los 3 servicios se resuelven por nombre |

### Estructura de Carpetas Propuesta

```
chatbot-cientifico/
├── docker-compose.yml          # Orquestación principal
├── .env                        # Variables de entorno (tokens, paths)
├── rasa/
│   ├── Dockerfile
│   ├── config.yml              # Pipeline NLU + políticas
│   ├── domain.yml              # Intents, entities, actions, responses
│   ├── credentials.yml         # Telegram channel config
│   ├── endpoints.yml           # Action server endpoint
│   ├── data/
│   │   ├── nlu.yml             # Ejemplos de entrenamiento NLU
│   │   ├── stories.yml         # Historias de conversación
│   │   └── rules.yml           # Reglas deterministas
│   └── models/                 # Modelos entrenados (persistido vía volumen)
├── actions/
│   ├── Dockerfile
│   ├── actions.py              # Custom Actions (orquestación GPU)
│   ├── requirements.txt
│   └── utils/
│       ├── docker_runner.py    # Wrapper para lanzar contenedores GPU
│       ├── gpu_manager.py      # Monitoreo VRAM / cola de tareas
│       └── file_manager.py     # Gestión de archivos entrada/salida
├── processors/                 # Imágenes Docker por repositorio científico
│   ├── cellpose/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── run.py              # Punto de entrada estandarizado
│   ├── stardist/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── run.py
│   ├── deepcell/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── run.py
│   ├── ilastik/
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── run.py
│   └── fiji-macro/
│       ├── Dockerfile
│       ├── requirements.txt
│       └── run.py
├── shared/                     # Volúmenes montados
│   ├── input/                  # Imágenes subidas por investigadores
│   ├── output/                 # Resultados procesados
│   ├── models/                 # Pesos de modelos pre-entrenados
│   └── logs/                   # Logs de procesamiento
└── scripts/
    ├── build_all.sh            # Construir todas las imágenes
    ├── test_gpu.sh             # Verificar acceso GPU
    └── setup_env.sh            # Setup inicial del servidor
```

### Por qué esta estructura

- **`processors/` aislados**: Cada repositorio científico vive en su propia carpeta con su propio `Dockerfile` y `requirements.txt`. Esto **elimina conflictos de dependencias** (ej. CellPose pide `torch==2.0` pero DeepCell necesita `tensorflow==2.12`).
- **`run.py` estandarizado**: Cada procesador expone la misma interfaz CLI: `python run.py --input /data/input/img.tif --output /data/output/ --params '{}'`. Esto permite que `actions.py` trate a todos los procesadores de forma uniforme.
- **`shared/`**: Un solo punto de montaje para datos. Los contenedores de procesamiento solo ven `/data/input` (lectura) y `/data/output` (escritura).

---

## Fase 2 — Bot Rasa Core + Telegram (Semana 3-4)

**Objetivo:** Bot funcional en Telegram que entiende intenciones del investigador, recibe imágenes y mantiene una conversación fluida.

### Hitos

| # | Tarea | Entregable | Criterio de éxito |
|---|-------|-----------|-------------------|
| 2.1 | Crear bot en Telegram vía BotFather | Token + webhook URL | Bot responde a `/start` |
| 2.2 | Configurar `credentials.yml` con canal Telegram | Archivo de credenciales | Rasa recibe mensajes de Telegram |
| 2.3 | Diseñar dominio NLU: intents y entities | `domain.yml` + `nlu.yml` | Rasa clasifica correctamente ≥ 5 intents |
| 2.4 | Escribir stories y rules | `stories.yml` + `rules.yml` | Flujos de conversación completos para cada tarea científica |
| 2.5 | Entrenar modelo Rasa | Modelo serializado en `models/` | `rasa test` con ≥85% accuracy en intents |
| 2.6 | Implementar recepción de imágenes | Handler en custom channel o action | Imagen guardada en `shared/input/` con UUID |

### Intents Propuestos

```yaml
intents:
  - saludar
  - despedir
  - pedir_segmentacion_celular       # CellPose / StarDist / DeepCell
  - pedir_conteo_celulas             # Conteo automatizado
  - pedir_analisis_fluorescencia     # Análisis de intensidad
  - pedir_tracking_celular           # Seguimiento temporal
  - pedir_macro_imagej               # Macros Fiji/ImageJ
  - seleccionar_herramienta          # "Usa CellPose" / "Prefiero StarDist"
  - consultar_estado                 # "¿Ya terminó mi análisis?"
  - pedir_ayuda                      # "¿Qué puedes hacer?"
  - enviar_parametros                # "diámetro=30, canales=grayscale"
```

### Flujo de Conversación Típico

```
Investigador: Hola, necesito segmentar estas células
Bot: ¡Hola! 🔬 Puedo ayudarte con segmentación celular.
     ¿Qué herramienta prefieres?
     1️⃣ CellPose (recomendado para general)
     2️⃣ StarDist (optimizado para núcleos)
     3️⃣ DeepCell (segmentación profunda)
Investigador: CellPose
Bot: Perfecto. Envíame la imagen y opcionalmente indica parámetros
     (ej: diámetro=30, modelo=cyto2)
Investigador: [envía imagen.tif]
Bot: 📥 Imagen recibida (2048x2048, 16-bit).
     🚀 Procesando con CellPose (modelo: cyto2, diámetro: auto)...
     ⏱️ Tiempo estimado: ~45 segundos.
[... procesamiento en GPU ...]
Bot: ✅ ¡Listo! Se detectaron 347 células.
     📊 [imagen con overlay de máscaras]
     📄 Archivo de máscaras disponible: resultado_001_masks.tif
```

---

## Fase 3 — Pipeline de Procesamiento Científico (Semana 5-7)

**Objetivo:** Contenedores GPU funcionales para cada repositorio científico, con interfaz estandarizada y acceso a GPU controlado.

### Hitos

| # | Tarea | Entregable | Criterio de éxito |
|---|-------|-----------|-------------------|
| 3.1 | Construir imagen Docker para CellPose | `processors/cellpose/Dockerfile` | `docker run --gpus all cellpose-processor` segmenta imagen de test |
| 3.2 | Construir imagen Docker para StarDist | `processors/stardist/Dockerfile` | Ídem con StarDist |
| 3.3 | Construir imagen Docker para DeepCell | `processors/deepcell/Dockerfile` | Ídem con DeepCell |
| 3.4 | Construir imagen Docker para Ilastik | `processors/ilastik/Dockerfile` | Ídem con Ilastik |
| 3.5 | Construir imagen Docker para Fiji/ImageJ | `processors/fiji-macro/Dockerfile` | Ídem con macro Fiji |
| 3.6 | Estandarizar interfaz `run.py` | Template + documentación | Todos los `run.py` aceptan `--input`, `--output`, `--params` |
| 3.7 | Implementar descarga de modelos pre-entrenados | Script de setup | Pesos descargados en `shared/models/` |

### Interfaz Estandarizada `run.py`

Cada procesador implementa este contrato:

```python
# processors/<nombre>/run.py
"""
Punto de entrada estandarizado para procesamiento científico.
Contrato:
  - INPUT:  /data/input/<filename>   (imagen original)
  - OUTPUT: /data/output/<job_id>/   (resultados)
  - PARAMS: JSON string con parámetros específicos del procesador
  - EXIT 0: éxito | EXIT 1: error (stderr capturado)
"""
import argparse, json, sys

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Ruta a imagen de entrada")
    parser.add_argument("--output", required=True, help="Directorio de salida")
    parser.add_argument("--params", default="{}", help="JSON con parámetros")
    args = parser.parse_args()

    params = json.loads(args.params)

    # ... lógica específica del procesador ...
    # Guardar resultados en args.output

if __name__ == "__main__":
    main()
```

### Patrón Dockerfile por Procesador

```dockerfile
# processors/cellpose/Dockerfile
FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y python3 python3-pip && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Instalar dependencias aisladas (cada contenedor tiene las suyas)
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY run.py .

# Volúmenes esperados
VOLUME ["/data/input", "/data/output", "/data/models"]

ENTRYPOINT ["python3", "run.py"]
```

> [!CAUTION]
> **Riesgo de VRAM:** Si dos investigadores envían tareas simultáneas, ambas competirán por la misma GPU. Solución integrada en Fase 4: **cola de tareas con verificación de VRAM disponible antes de lanzar un contenedor.**

---

## Fase 4 — Orquestación, Seguridad y Producción (Semana 8-10)

**Objetivo:** Sistema robusto con cola de tareas, control de acceso, manejo de errores, y monitoreo.

### Hitos

| # | Tarea | Entregable | Criterio de éxito |
|---|-------|-----------|-------------------|
| 4.1 | Implementar `docker_runner.py` | Módulo Python | Lanza contenedores GPU de forma asíncrona |
| 4.2 | Implementar `gpu_manager.py` | Módulo Python | Consulta VRAM libre vía `nvidia-smi`, encolamiento |
| 4.3 | Implementar cola de tareas (Redis/SQLite) | Servicio de cola | Tareas FIFO con estado (queued → running → done/failed) |
| 4.4 | Conectar `actions.py` con orquestación | Custom Actions completas | Bot dispara procesamiento sin bloquear el event loop |
| 4.5 | Whitelist de usuarios Telegram | Middleware de seguridad | Solo chat IDs autorizados procesan imágenes |
| 4.6 | Limpieza automática de archivos | Cron job o script | Archivos en `shared/` mayores a 7 días se eliminan |
| 4.7 | Logging y monitoreo | Stack de logs | Logs centralizados, alertas en errores |
| 4.8 | Documentación de operación | README + runbooks | Instrucciones para añadir un nuevo procesador |

### Orquestación Asíncrona — Diseño Clave

El cuello de botella crítico: **`actions.py` de Rasa es síncrono por defecto.** Si lanzamos un contenedor GPU que tarda 60 segundos, el Action Server queda bloqueado.

**Solución: Fire-and-poll con job IDs.**

```mermaid
sequenceDiagram
    participant U as Investigador
    participant R as Rasa
    participant A as Action Server
    participant Q as Cola (Redis/SQLite)
    participant D as Docker GPU

    U->>R: "Segmentar con CellPose" + imagen
    R->>A: action_procesar_imagen
    A->>A: Guardar imagen en shared/input/
    A->>Q: Encolar job {id, processor, input, params}
    A->>U: "📥 Recibido. Job #abc123 en cola (posición 1)"
    
    Note over Q,D: Worker async (loop independiente)
    Q->>D: docker run --gpus all cellpose ...
    D->>D: Procesamiento GPU (~60s)
    D->>Q: EXIT 0, resultados en /data/output/abc123/
    
    Note over A: Polling o callback
    A->>U: "✅ Job #abc123 completado. 347 células."
    A->>U: [imagen resultado]
```

### Políticas de Seguridad

| Política | Implementación |
|----------|---------------|
| **Whitelist de usuarios** | Lista de `chat_id` en `.env` o base de datos. Middleware en Action Server valida antes de ejecutar |
| **Límite de tamaño de archivo** | Validar `file_size` < 100MB antes de descargar de Telegram |
| **Rate limiting** | Máximo 5 jobs/hora por usuario (configurable) |
| **Aislamiento de contenedores** | Contenedores GPU corren con `--read-only` en `/app`, solo escriben en `/data/output` |
| **Limpieza automática** | Cron: `find /shared/output -mtime +7 -delete` |
| **Sin acceso a red** | Contenedores de procesamiento corren con `--network none` |
| **Logs de auditoría** | Cada job registra: usuario, timestamp, procesador, duración, resultado |

### Escalabilidad: Añadir un Nuevo Procesador

Para añadir un 6to o 7mo repositorio, el proceso es:

```bash
# 1. Crear carpeta
mkdir -p processors/nuevo-repo/

# 2. Crear Dockerfile + requirements.txt + run.py (siguiendo el template)
# 3. Construir imagen
docker build -t nuevo-repo-processor processors/nuevo-repo/

# 4. Registrar en el registry de procesadores (archivo JSON/YAML)
# processors/registry.yml:
#   nuevo-repo:
#     image: nuevo-repo-processor
#     gpu_required: true
#     estimated_time: "120s"
#     description: "Descripción del análisis"

# 5. Añadir intent y ejemplos en data/nlu.yml
# 6. Añadir story/rule en data/stories.yml
# 7. Re-entrenar Rasa: rasa train
```

> [!IMPORTANT]
> **No se modifica `actions.py`** para añadir un nuevo procesador. El Action Server lee `registry.yml` dinámicamente y construye el comando `docker run` basado en la configuración. Esta es la clave de la escalabilidad.

---

## Resumen de Riesgos y Mitigaciones

| Riesgo | Impacto | Mitigación |
|--------|---------|------------|
| Saturación VRAM con jobs simultáneos | Job falla con OOM | `gpu_manager.py` consulta `nvidia-smi` antes de lanzar. Cola FIFO si no hay VRAM suficiente |
| Imagen corrupta o formato no soportado | Error silencioso | Validación de formato (TIFF, PNG, JPEG) y dimensiones antes de encolar |
| Contenedor se cuelga (deadlock) | Job nunca termina | Timeout configurable por procesador (default: 10 min). `docker kill` si excede |
| Disco lleno por resultados acumulados | Sistema se detiene | Limpieza automática + alerta si `shared/` > 80% capacidad |
| Token de Telegram expuesto | Acceso no autorizado al bot | Token en `.env` (no en Git), `.gitignore` configurado |
| Dependencias científicas incompatibles | Build falla | Cada procesador en su propio Dockerfile con pinning de versiones |

---

## Cronograma Visual

```mermaid
gantt
    title Roadmap — Bot Científico
    dateFormat  YYYY-MM-DD
    
    section Fase 1: Infraestructura
    NVIDIA drivers + toolkit     :f1a, 2026-03-15, 3d
    Estructura de proyecto       :f1b, after f1a, 2d
    docker-compose.yml base      :f1c, after f1b, 3d
    Volúmenes y red              :f1d, after f1c, 2d
    
    section Fase 2: Bot Rasa
    Bot Telegram + credenciales  :f2a, after f1d, 2d
    Dominio NLU                  :f2b, after f2a, 4d
    Stories y rules              :f2c, after f2b, 3d
    Entrenamiento + test         :f2d, after f2c, 3d
    Recepción de imágenes        :f2e, after f2d, 2d
    
    section Fase 3: Procesamiento
    Dockerfile CellPose          :f3a, after f2e, 3d
    Dockerfile StarDist          :f3b, after f3a, 2d
    Dockerfile DeepCell          :f3c, after f3b, 2d
    Dockerfile Ilastik           :f3d, after f3c, 2d
    Dockerfile Fiji              :f3e, after f3d, 2d
    Estandarización run.py       :f3f, after f2e, 5d
    
    section Fase 4: Producción
    docker_runner.py             :f4a, after f3e, 3d
    gpu_manager.py               :f4b, after f4a, 3d
    Cola de tareas               :f4c, after f4b, 3d
    actions.py integración       :f4d, after f4c, 4d
    Seguridad y limpieza         :f4e, after f4d, 3d
    Documentación                :f4f, after f4e, 2d
```

---

## Verificación del Roadmap

### Validación por Fase

- **Fase 1:** Ejecutar `docker run --gpus all nvidia/cuda:12.2.0-base-ubuntu22.04 nvidia-smi` y confirmar output con GPU detectada. Ejecutar `docker compose up` y verificar que los 3 servicios están healthy.
- **Fase 2:** Enviar mensajes desde Telegram y confirmar que Rasa responde. Ejecutar `rasa test` y verificar accuracy ≥ 85%.
- **Fase 3:** Ejecutar cada contenedor de procesador manualmente con una imagen de test y confirmar resultado válido.
- **Fase 4:** Enviar 3 tareas simultáneas desde Telegram y confirmar que se encolan correctamente y se procesan en secuencia sin OOM.

### Prueba de Humo End-to-End

1. Investigador envía imagen `.tif` al bot
2. Bot pregunta herramienta
3. Investigador selecciona "CellPose"
4. Bot confirma recepción y posición en cola
5. Procesamiento en GPU (~30-60s)
6. Bot devuelve imagen con overlay + métricas
7. Archivos disponibles en `shared/output/<job_id>/`
