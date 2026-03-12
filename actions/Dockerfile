# ============================================
# Action Server — Dockerfile
# ============================================
# Incluye: Rasa SDK + docker-py (para lanzar contenedores GPU)
# ============================================
FROM python:3.10-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Puerto Action Server
EXPOSE 5055

# Comando por defecto
CMD ["python", "-m", "rasa_sdk", "--actions", "actions", "--port", "5055"]
