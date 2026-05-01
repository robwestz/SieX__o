"""FastAPI router — all /api endpoints for the SiE_Xo knowledge-graph service."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from networkx.readwrite import json_graph
from pydantic import BaseModel, Field

from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine
from sie_x_graphify.plugins.registry import PluginRegistry

_log = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

# ---------------------------------------------------------------------------
# Dependency — engine singleton injected via FastAPI DI
# ---------------------------------------------------------------------------

_engine_instance: KnowledgeGraphEngine | None = None


def get_engine() -> KnowledgeGraphEngine:
    """Return the shared engine instance (set by main.py at startup)."""
    if _engine_instance is None:
        raise RuntimeError("Engine not initialised — call set_engine() at app startup.")
    return _engine_instance


def set_engine(engine: KnowledgeGraphEngine) -> None:
    """Called by main.py to inject the configured engine."""
    global _engine_instance  # noqa: PLW0603
    _engine_instance = engine


EngineDep = Annotated[KnowledgeGraphEngine, Depends(get_engine)]

# ---------------------------------------------------------------------------
# Plugin registry — loaded once at import time from SIEX_PLUGIN_DIR
# ---------------------------------------------------------------------------

_plugin_registry = PluginRegistry()

_plugin_dir_env = os.environ.get("SIEX_PLUGIN_DIR")
if _plugin_dir_env:
    _plugin_dir = Path(_plugin_dir_env)
    if _plugin_dir.exists():
        try:
            _plugin_registry.load_directory(_plugin_dir)
        except Exception:  # noqa: BLE001
            _log.warning("Failed to load plugins from %s", _plugin_dir, exc_info=True)
    else:
        _log.warning("SIEX_PLUGIN_DIR=%s does not exist — no plugins loaded.", _plugin_dir)

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------


class IngestRequest(BaseModel):
    text: str
    source_name: str = Field(default="snippet.py")


class IngestResponse(BaseModel):
    node_ids: list[str]
    graph_path: str


class QueryResponse(BaseModel):
    hits: list[dict[str, Any]]


class GraphResponse(BaseModel):
    nodes: list[dict[str, Any]]
    links: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/ingest", response_model=IngestResponse)
def ingest(body: IngestRequest, engine: EngineDep) -> IngestResponse:
    node_ids = engine.ingest_text(body.text, source_name=body.source_name)
    return IngestResponse(node_ids=node_ids, graph_path=str(engine.graph_path))


@router.get("/query", response_model=QueryResponse)
def query(
    engine: EngineDep,
    q: str = Query(..., description="Search term", max_length=512),
    max_results: int = Query(default=10, ge=1, le=100),
) -> QueryResponse:
    """Search the knowledge graph and apply registered post-processing plugins.

    Args:
        engine: Injected engine dependency.
        q: Search term (max 512 characters).
        max_results: Maximum number of results to return (1–100).

    Returns:
        QueryResponse with the (possibly plugin-processed) list of hits.
    """
    raw_hits = engine.query(q, max_results=max_results)
    processed_hits = _plugin_registry.apply_all(raw_hits)
    _log.debug(
        "query=%r max_results=%d raw=%d processed=%d",
        q,
        max_results,
        len(raw_hits),
        len(processed_hits),
    )
    return QueryResponse(hits=processed_hits)


@router.get("/graph", response_model=GraphResponse)
def get_graph(engine: EngineDep) -> GraphResponse:
    if not engine.graph_path.exists():
        return GraphResponse(nodes=[], links=[])
    G = engine._load_graph()
    try:
        data = json_graph.node_link_data(G, edges="links")
    except TypeError:
        data = json_graph.node_link_data(G)
    return GraphResponse(
        nodes=list(data.get("nodes", [])),
        links=list(data.get("links", [])),
    )
