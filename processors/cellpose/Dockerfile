# =======================================================
# CellPose Processor — Dockerfile
# =======================================================
# Segmentación celular generalista con GPU.
# Ref: https://github.com/MouseLand/cellpose
# =======================================================
FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 \
        python3-pip \
        python3-dev \
        libgl1-mesa-glx \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY run.py .

# Volúmenes esperados (montados en runtime)
VOLUME ["/data/input", "/data/output", "/data/models"]

ENTRYPOINT ["python3", "run.py"]
