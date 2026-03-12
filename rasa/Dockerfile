# ============================================
# Rasa Server — Dockerfile
# ============================================
# Imagen base: Rasa Open Source 3.6
# Incluye: NLU pipeline, Core policies, Telegram channel
# ============================================
FROM rasa/rasa:3.6.20-full

# Cambiar a root para instalar dependencias adicionales
USER root

# Dependencias de sistema (para procesamiento de imágenes entrantes)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Copiar configuración del proyecto
WORKDIR /app

COPY config.yml       /app/config.yml
COPY domain.yml       /app/domain.yml
COPY credentials.yml  /app/credentials.yml
COPY endpoints.yml    /app/endpoints.yml
COPY data/            /app/data/

# Directorio de modelos (persistido vía volumen)
RUN mkdir -p /app/models

# Volver a usuario rasa (no root en runtime)
USER 1001

# Puerto API
EXPOSE 5005

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:5005/ || exit 1
