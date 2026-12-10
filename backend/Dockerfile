# Production FastAPI + Google ADK + Embedded ChromaDB + CPU Sentence Transformers
FROM python:3.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/data/hf_cache \
    TORCH_HOME=/app/data/torch_cache \
    STORAGE_ROOT=/app/data/storage \
    SHARED_VECTOR_STORE_DIR=/app/data/shared_vector_store

WORKDIR /app

# Create non-root user and persistent data directories
RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid appgroup --shell /bin/false --create-home appuser \
    && mkdir -p /app/data/hf_cache /app/data/torch_cache /app/data/storage /app/data/shared_vector_store

# Upgrade pip for PEP 625 metadata support, install CPU-only PyTorch to avoid
# multi-GB CUDA dependencies, then install pinned production packages.
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir -r /app/requirements.txt \
    && pip check

# Copy application packages (secrets and test folders excluded via .dockerignore)
COPY career_assistant /app/career_assistant
COPY backend /app/backend

RUN sed -i 's/\r$//' /app/backend/entrypoint.sh \
    && chmod +x /app/backend/entrypoint.sh \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=25s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"

ENTRYPOINT ["/app/backend/entrypoint.sh"]

