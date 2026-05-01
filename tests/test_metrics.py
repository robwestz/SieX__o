"""Tests for the Prometheus /metrics endpoint (T18).

Each test builds a fully isolated FastAPI test app with a fresh
``CollectorRegistry`` so metric state never leaks between tests.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import CollectorRegistry
from prometheus_client.parser import text_string_to_metric_families

from sie_x_graphify.api.metrics import (
    PrometheusMiddleware,
    make_metrics,
    make_metrics_router,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_app(registry: CollectorRegistry) -> FastAPI:
    """Return a minimal FastAPI app wired with isolated Prometheus instruments.

    Args:
        registry: A fresh ``CollectorRegistry`` to bind metrics against.

    Returns:
        A ``FastAPI`` instance with ``PrometheusMiddleware`` and the
        ``/metrics`` router mounted, plus a ``/healthz`` stub endpoint.
    """
    req_total, req_duration, nodes_gauge, emb_gauge = make_metrics(registry)

    app = FastAPI()
    app.add_middleware(
        PrometheusMiddleware,
        requests_counter=req_total,
        duration_histogram=req_duration,
    )

    router = make_metrics_router(
        registry=registry,
        graph_nodes_gauge=nodes_gauge,
        embeddings_gauge=emb_gauge,
        node_count_callback=lambda: 42,
        embeddings_count_callback=lambda: 7,
    )
    app.include_router(router)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def isolated_registry() -> CollectorRegistry:
    """Provide a fresh CollectorRegistry for each test."""
    return CollectorRegistry(auto_describe=True)


@pytest.fixture()
def metrics_client(isolated_registry: CollectorRegistry) -> TestClient:
    """TestClient backed by an isolated app+registry."""
    app = _make_app(isolated_registry)
    return TestClient(app, raise_server_exceptions=True)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_metrics_endpoint_returns_200(metrics_client: TestClient) -> None:
    """GET /metrics must return HTTP 200."""
    resp = metrics_client.get("/metrics")
    assert resp.status_code == 200


def test_metrics_content_type_starts_with_text_plain(metrics_client: TestClient) -> None:
    """Content-Type header must start with 'text/plain'."""
    resp = metrics_client.get("/metrics")
    ct = resp.headers.get("content-type", "")
    assert ct.startswith("text/plain"), f"Unexpected Content-Type: {ct!r}"


def test_metrics_body_contains_requests_total(metrics_client: TestClient) -> None:
    """Response body must contain the siex_http_requests_total metric family."""
    resp = metrics_client.get("/metrics")
    assert "siex_http_requests_total" in resp.text


def test_requests_total_increments_after_hit(metrics_client: TestClient) -> None:
    """siex_http_requests_total must increase after one request to /healthz."""
    # Baseline scrape — establishes initial body length
    before_text = metrics_client.get("/metrics").text

    # Hit a non-metrics endpoint to trigger the counter
    metrics_client.get("/healthz")

    # Second scrape — must include the /healthz label combination
    after_text = metrics_client.get("/metrics").text

    assert "healthz" in after_text, (
        "Expected /healthz label in metrics after hitting that endpoint"
    )
    assert len(after_text) > len(before_text), (
        "Metrics body did not grow after hitting /healthz — counter did not increment"
    )


def test_metrics_body_parses_cleanly(metrics_client: TestClient) -> None:
    """Output must be parseable by prometheus_client's exposition parser without error."""
    resp = metrics_client.get("/metrics")
    families = list(text_string_to_metric_families(resp.text))
    assert len(families) > 0, "Parser returned zero metric families"


def test_gauge_values_reflect_callbacks(metrics_client: TestClient) -> None:
    """Gauge values must match the values returned by the node/embeddings callbacks."""
    resp = metrics_client.get("/metrics")
    body = resp.text

    assert "siex_graph_nodes" in body, "siex_graph_nodes gauge missing from /metrics"
    assert "siex_embeddings_indexed" in body, (
        "siex_embeddings_indexed gauge missing from /metrics"
    )

    # Verify numeric values are rendered (prometheus text uses float notation)
    assert any(v in body for v in (" 42.0", " 42\n", "42.0\n")), (
        f"Expected gauge value 42 in body:\n{body}"
    )
    assert any(v in body for v in (" 7.0", " 7\n", "7.0\n")), (
        f"Expected gauge value 7 in body:\n{body}"
    )


def test_metrics_not_in_openapi_schema(isolated_registry: CollectorRegistry) -> None:
    """GET /metrics must not appear in the OpenAPI docs (include_in_schema=False)."""
    app = _make_app(isolated_registry)
    client = TestClient(app)
    openapi = client.get("/openapi.json").json()
    paths = openapi.get("paths", {})
    assert "/metrics" not in paths, "/metrics must be hidden from OpenAPI schema"


def test_make_metrics_raises_on_none_registry() -> None:
    """make_metrics(None) must raise ValueError — failure-path guard."""
    with pytest.raises(ValueError, match="registry must not be None"):
        make_metrics(None)  # type: ignore[arg-type]
