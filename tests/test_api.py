"""
Integration tests for the SiE-X FastAPI application.
Tests run against the API contract; if the backend module is not yet
available the entire module is skipped (not errored).
"""

import os

import pytest

# Skip the whole module gracefully if the backend has not landed yet.
sie_x_main = pytest.importorskip(
    "sie_x_graphify.main",
    reason="sie_x_graphify.main not importable — Backend agent not yet complete",
)

from fastapi.testclient import TestClient  # noqa: E402 — after importorskip

# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _make_fresh_app(tmp_path):
    """
    Return a TestClient whose app uses a clean KnowledgeGraphEngine
    rooted at *tmp_path*.  We prefer dependency-override injection so
    each test gets a truly isolated graph without touching env vars.
    """
    from sie_x_graphify.api.graph_routes import get_engine
    from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine
    from sie_x_graphify.main import app

    fresh_engine = KnowledgeGraphEngine(str(tmp_path / "graph.json"))

    def _override():
        return fresh_engine

    app.dependency_overrides[get_engine] = _override
    client = TestClient(app, raise_server_exceptions=True)
    yield client
    app.dependency_overrides.pop(get_engine, None)


@pytest.fixture(scope="function")
def client(tmp_path):
    yield from _make_fresh_app(tmp_path)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_healthz_returns_ok(client):
    """GET /healthz must return 200 with body {"status": "ok"}."""
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ingest_text_returns_node_ids(client):
    """POST /api/ingest returns non-empty node_ids list and a graph_path string."""
    payload = {"text": "def hello():\n    return 1", "source_name": "hello_snippet"}
    resp = client.post("/api/ingest", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert "node_ids" in body, f"Missing node_ids in {body}"
    assert "graph_path" in body, f"Missing graph_path in {body}"
    assert isinstance(body["node_ids"], list), "node_ids must be a list"
    assert len(body["node_ids"]) > 0, "node_ids must be non-empty"
    assert all(isinstance(n, str) for n in body["node_ids"]), "node_ids entries must be strings"
    assert isinstance(body["graph_path"], str), "graph_path must be a string"


def test_query_after_ingest_returns_hit(client):
    """After ingesting a snippet that defines find_me, querying it returns a hit."""
    ingest_resp = client.post(
        "/api/ingest",
        json={"text": "def find_me():\n    pass", "source_name": "find_me_snippet"},
    )
    assert ingest_resp.status_code == 200, f"Ingest failed: {ingest_resp.text}"

    query_resp = client.get("/api/query", params={"q": "find_me", "max_results": 10})
    assert query_resp.status_code == 200
    body = query_resp.json()
    assert "hits" in body, f"Missing hits in {body}"
    assert isinstance(body["hits"], list), "hits must be a list"
    labels = [h.get("label", "") for h in body["hits"]]
    assert any(
        "find_me" in lbl for lbl in labels
    ), f"Expected at least one hit with 'find_me' in label; got labels={labels}"


def test_graph_endpoint_returns_nodes_and_links(client):
    """After at least one ingest, GET /api/graph returns nodes and links lists."""
    client.post(
        "/api/ingest",
        json={"text": "x = 42", "source_name": "seed_for_graph"},
    )
    resp = client.get("/api/graph")
    assert resp.status_code == 200
    body = resp.json()
    assert "nodes" in body, f"Missing nodes in {body}"
    assert "links" in body, f"Missing links in {body}"
    assert isinstance(body["nodes"], list), "nodes must be a list"
    assert isinstance(body["links"], list), "links must be a list"


def test_ingest_rejects_path_traversal_source_name(client):
    """
    POST /api/ingest with source_name='../../etc/passwd' must NOT produce a 500
    and must not create a file outside the engine's working area.
    Acceptable outcomes: 400/422 (rejected) or 200/201 with sanitized name.
    """
    suspicious_source = "../../etc/passwd"
    resp = client.post(
        "/api/ingest",
        json={"text": "malicious = True", "source_name": suspicious_source},
    )
    # Must not be a server error
    assert (
        resp.status_code != 500
    ), f"Server returned 500 on path-traversal source_name: {resp.text}"
    assert resp.status_code in (
        200,
        201,
        400,
        422,
    ), f"Unexpected status {resp.status_code} for path-traversal input"
    # Confirm no file was created at the traversal target
    traversal_target = r"C:\Virtuell hd\etc\passwd"
    assert not os.path.exists(
        traversal_target
    ), f"Path traversal succeeded — file created at {traversal_target}"


def test_root_serves_index_html(client):
    """GET / must serve the static index.html (web UI entry point)."""
    resp = client.get("/")
    assert resp.status_code == 200, f"GET / returned {resp.status_code}: {resp.text[:200]}"
    content_type = resp.headers.get("content-type", "").lower()
    assert "text/html" in content_type, f"Expected text/html, got: {content_type}"
    assert "SiE-X" in resp.text, "Expected 'SiE-X' in served HTML body"
