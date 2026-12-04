FROM python:3.12-slim AS dependencies
WORKDIR /build
COPY backend/requirements*.txt ./
RUN python -m venv /opt/kisanvaani && /opt/kisanvaani/bin/pip install --no-cache-dir -r requirements-assistant.txt

FROM python:3.12-slim AS runtime
ENV PATH="/opt/kisanvaani/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/cache/huggingface
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid 10001 --create-home app \
    && mkdir -p /cache/huggingface && chown -R app:app /cache
WORKDIR /app
COPY --from=dependencies /opt/kisanvaani /opt/kisanvaani
COPY backend ./backend
COPY scripts ./scripts
COPY data/kisanvaani-data-pack ./data/kisanvaani-data-pack
USER app
EXPOSE 8000
CMD ["python", "-m", "scripts.container_bootstrap", "serve"]
