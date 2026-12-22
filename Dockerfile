FROM node:24-bookworm-slim AS node
FROM python:3.12-slim
COPY --from=node /usr/local/bin/node /usr/local/bin/node

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/storage/downloads \
    && chmod -R 777 /app/storage

ENV PORT=7860 \
    BIND=0.0.0.0 \
    DOWNLOAD_PATH=/app/storage/downloads \
    DB_PATH=/app/storage/downloader.db

EXPOSE 7860

CMD ["python", "server.py"]
