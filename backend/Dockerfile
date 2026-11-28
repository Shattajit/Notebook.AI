FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
# 'ml' extra = sentence-transformers + CPU-only torch (embeddings run locally, no paid API)
RUN uv sync --frozen --no-dev --extra ml --no-install-project
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
COPY scripts ./scripts
ENV PYTHONPATH=/app/src \
    PATH="/app/.venv/bin:$PATH" \
    HF_HOME=/home/app/.cache/huggingface \
    PYTHONUNBUFFERED=1
RUN useradd -m app \
    && mkdir -p /data/storage /home/app/.cache/huggingface \
    && chown -R app /app /data /home/app
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
