FROM node:22-bookworm-slim AS web
COPY web /src
RUN cd /src && npm ci --no-audit --no-fund && npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMBA_CACHE_DIR=/app/data/numba
WORKDIR /app
COPY --from=web /src/dist web/dist
RUN --mount=type=bind,target=/source \
    apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* && \
    pip install --no-cache-dir --no-compile -r /source/requirements.txt && \
    cp -r /source/api /source/migrations /source/alembic.ini . && \
    chmod -R a+rX api migrations alembic.ini web && useradd --create-home retail && mkdir data && chown retail:retail data
USER retail
EXPOSE 8100
CMD ["sh","-c","python -m api.init && exec uvicorn api.main:app --host 0.0.0.0 --port 8100"]
