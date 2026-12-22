FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=10000 \
    DARK_POOL_DB_PATH=/data/dark_pool.sqlite3

WORKDIR /app
COPY requirements.txt .
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 sniper \
    && mkdir -p /data \
    && chown sniper:sniper /data

COPY dark_pool_sniper_service.py .
USER 10001:10001
EXPOSE 10000
CMD ["python", "dark_pool_sniper_service.py"]
