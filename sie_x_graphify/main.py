"""ASGI application entry-point for the SiE_Xo knowledge-graph service."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

# Bootstrap: put vendored graphify-5/ on sys.path so `import graphify` works
# under uvicorn without a separate `pip install -e graphify-5/`. Mirrors what
# tests/conftest.py does for pytest. Must run BEFORE any import that
# transitively touches `graphify.*` (i.e. before importing graph_routes).
_VENDORED_GRAPHIFY = Path(__file__).resolve().parent.parent / "graphify-5"
if _VENDORED_GRAPHIFY.is_dir() and str(_VENDORED_GRAPHIFY) not in sys.path:
    sys.path.insert(0, str(_VENDORED_GRAPHIFY))

from fastapi import FastAPI  # noqa: E402 — after sys.path bootstrap
from fastapi.staticfiles import StaticFiles  # noqa: E402

from sie_x_graphify.api.graph_routes import router, set_engine  # noqa: E402
from sie_x_graphify.api.metrics import PrometheusMiddleware, metrics_router  # noqa: E402
from sie_x_graphify.api.security_headers import SecurityHeadersMiddleware  # noqa: E402
from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine  # noqa: E402

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine setup
# ---------------------------------------------------------------------------

_DEFAULT_GRAPH_PATH = "graphify-out/graph.json"
_graph_path = os.environ.get("SIEX_GRAPH_PATH", _DEFAULT_GRAPH_PATH)
_engine = KnowledgeGraphEngine(graph_path=_graph_path)
set_engine(_engine)

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------

app = FastAPI(title="SiE_Xo Knowledge Graph", version="0.2.0")

# Security headers must be registered first so they appear on every response,
# including auth-rejected requests handled by later middleware.
app.add_middleware(SecurityHeadersMiddleware)

# Prometheus instrumentation — records latency + request count per route.
app.add_middleware(PrometheusMiddleware)

app.include_router(router)
app.include_router(metrics_router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


# Mount static files if the directory exists (Frontend agent creates static/index.html)
_static_dir = Path(__file__).resolve().parent.parent / "static"
if _static_dir.exists():
    app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="static")

# ---------------------------------------------------------------------------
# Run helper (used by console_scripts entry-point)
# ---------------------------------------------------------------------------


def run() -> None:
    import uvicorn

    uvicorn.run("sie_x_graphify.main:app", host="127.0.0.1", port=8000)
