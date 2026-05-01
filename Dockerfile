# SiE-X — Production Dockerfile
# Build:  docker build -t siex .
# Run:    docker run -p 8000:8000 --env-file .env siex

# ---------------------------------------------------------------------------
# Stage 1: builder — install Python deps into an isolated prefix
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS builder

WORKDIR /build

# System deps required by binary wheels (cryptography, scipy, etc.)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to maximise layer-cache reuse
COPY requirements.txt ./

RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------------------------------------------------------------------------
# Stage 2: minimal runtime image
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# Runtime libs needed by numpy / SQLAlchemy C extensions; curl for healthcheck
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libstdc++6 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user — runs the server without elevated privileges
RUN useradd -m appuser

WORKDIR /app

# Bring in installed packages from builder stage
COPY --from=builder /install /usr/local

# Copy pyproject.toml before application source so that a metadata-only change
# does not invalidate the sie_x_graphify/ layer (build-cache optimisation).
COPY pyproject.toml /app/pyproject.toml

# Copy application source
COPY sie_x_graphify/ /app/sie_x_graphify/

# graphify-5 is a vendored package that sie_x_graphify/main.py and __init__.py
# bootstrap onto sys.path at startup. It must be present inside the image so
# `import graphify` resolves correctly when running under uvicorn.
COPY graphify-5/ /app/graphify-5/

# Static frontend assets (optional — served by FastAPI StaticFiles if present)
COPY static/ /app/static/

# graphify-out is mounted as a named volume (see docker-compose.yml);
# create the mount point and hand ownership to appuser.
RUN mkdir -p /app/graphify-out && chown appuser:appuser /app/graphify-out

ENV PYTHONPATH=/app
ENV SIEX_GRAPH_PATH=/app/graphify-out/graph.json

EXPOSE 8000

# Health check uses the /healthz endpoint defined in sie_x_graphify/main.py
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/healthz || exit 1

# Switch to non-root for runtime
USER appuser

CMD ["python", "-m", "uvicorn", "sie_x_graphify.main:app", \
     "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]
