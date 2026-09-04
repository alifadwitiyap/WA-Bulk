FROM python:3.11-slim

WORKDIR /app

# System deps (openpyxl needs nothing extra)
RUN apt-get update && apt-get install -y --no-install-recommends curl tzdata \
    && rm -rf /var/lib/apt/lists/*

ENV TZ=Asia/Jakarta

# Install python deps first (cache-friendly)
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e .

# Copy rest of project (app.py, .env.example, scripts, etc.)
COPY app.py ./
COPY scripts/ scripts/

# Create runtime dirs (will be volumes in compose)
RUN mkdir -p data logs

# Entrypoint
COPY scripts/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

EXPOSE 8501 8502

ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["docker-entrypoint.sh"]
