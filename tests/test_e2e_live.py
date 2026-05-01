"""Live uvicorn E2E test suite.

Spins up a real uvicorn subprocess on a random free port, waits for the
server to become ready (exponential-backoff poll on /healthz), runs tests
against the live HTTP stack, then tears down the process in a try/finally
block so no orphan processes are left behind.
"""

from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import time
from collections.abc import Generator

import httpx
import pytest

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _free_port() -> int:
    """Return a currently-unused TCP port on localhost.

    Binds a socket to port 0 (kernel picks a free port), reads back the
    assigned port number, then immediately closes the socket so uvicorn
    can bind to it.

    Returns:
        An unused port number.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_ready(base_url: str, timeout: float = 30.0) -> None:
    """Poll /healthz until the server responds 200 or *timeout* elapses.

    Uses exponential backoff (0.1s → 0.2s → 0.4s … capped at 2s) to avoid
    hammering the process during startup.

    Args:
        base_url: Root URL of the running server (e.g. ``http://127.0.0.1:PORT``).
        timeout: Maximum seconds to wait before raising.

    Raises:
        RuntimeError: If the server does not respond 200 within *timeout* seconds.
    """
    deadline = time.monotonic() + timeout
    delay = 0.1
    last_exc: Exception | None = None

    while time.monotonic() < deadline:
        try:
            resp = httpx.get(f"{base_url}/healthz", timeout=2.0)
            if resp.status_code == 200:
                _log.debug("Server ready at %s", base_url)
                return
        except httpx.TransportError as exc:
            last_exc = exc

        sleep_for = min(delay, deadline - time.monotonic())
        if sleep_for > 0:
            time.sleep(sleep_for)
        delay = min(delay * 2, 2.0)

    raise RuntimeError(
        f"Server at {base_url} did not become ready within {timeout}s"
        + (f": {last_exc}" if last_exc else "")
    )


# ---------------------------------------------------------------------------
# Session-scoped fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def live_server(tmp_path_factory: pytest.TempPathFactory) -> Generator[str, None, None]:
    """Start a real uvicorn subprocess and yield its base URL.

    The subprocess uses an isolated ``SIEX_GRAPH_PATH`` so it never touches
    the development-server's graph.  ``SIEX_API_KEY`` is unset to run in
    dev (no-auth) mode.

    Yields:
        Base URL string, e.g. ``"http://127.0.0.1:54321"``.
    """
    port = _free_port()
    graph_file = tmp_path_factory.mktemp("live_server") / "live_graph.json"
    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["SIEX_GRAPH_PATH"] = str(graph_file)
    env.pop("SIEX_API_KEY", None)  # dev mode — no auth required

    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "sie_x_graphify.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]

    _log.info("Starting live server: %s", " ".join(cmd))
    proc = subprocess.Popen(  # noqa: S603 — controlled args, no user input
        cmd,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        _wait_for_ready(base_url, timeout=30.0)
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            _log.warning("Server did not terminate gracefully — killing PID %d", proc.pid)
            proc.kill()
            proc.wait()
        _log.info("Live server (PID %d) stopped.", proc.pid)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_live_healthz(live_server: str) -> None:
    """GET /healthz on the live server returns 200 and ``{"status": "ok"}``.

    Args:
        live_server: Pytest fixture providing the server's base URL.
    """
    resp = httpx.get(f"{live_server}/healthz", timeout=10.0)
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    assert resp.json() == {"status": "ok"}, f"Unexpected body: {resp.json()}"


def test_live_ingest_then_query(live_server: str) -> None:
    """POST /api/ingest returns node_ids; GET /api/query returns the ingested label.

    Ingests a snippet containing a uniquely named function, then queries for
    that function name and asserts the hit appears in the result set.

    Args:
        live_server: Pytest fixture providing the server's base URL.
    """
    with httpx.Client(base_url=live_server, timeout=15.0) as client:
        # Ingest
        ingest_resp = client.post(
            "/api/ingest",
            json={
                "text": "def live_e2e_unique_fn():\n    return 42",
                "source_name": "live_e2e_snippet.py",
            },
        )
        assert ingest_resp.status_code == 200, (
            f"Ingest failed ({ingest_resp.status_code}): {ingest_resp.text}"
        )
        body = ingest_resp.json()
        assert "node_ids" in body, f"Missing node_ids: {body}"
        assert len(body["node_ids"]) > 0, "Expected at least one ingested node"

        # Query
        query_resp = client.get(
            "/api/query",
            params={"q": "live_e2e_unique_fn", "max_results": 10},
        )
        assert query_resp.status_code == 200, (
            f"Query failed ({query_resp.status_code}): {query_resp.text}"
        )
        hits = query_resp.json().get("hits", [])
        assert isinstance(hits, list), f"hits must be a list; got {type(hits)}"
        labels = [h.get("label", "") for h in hits]
        assert any("live_e2e_unique_fn" in lbl for lbl in labels), (
            f"Expected hit containing 'live_e2e_unique_fn' in labels={labels}"
        )


def test_live_graph_endpoint(live_server: str) -> None:
    """GET /api/graph returns nodes and links lists after at least one ingest.

    Performs a fresh ingest so the graph is non-empty, then fetches the full
    graph representation and validates the response schema.

    Args:
        live_server: Pytest fixture providing the server's base URL.
    """
    with httpx.Client(base_url=live_server, timeout=15.0) as client:
        # Seed the graph
        seed_resp = client.post(
            "/api/ingest",
            json={"text": "x = 99", "source_name": "graph_seed.py"},
        )
        assert seed_resp.status_code == 200, (
            f"Seed ingest failed ({seed_resp.status_code}): {seed_resp.text}"
        )

        graph_resp = client.get("/api/graph")
        assert graph_resp.status_code == 200, (
            f"GET /api/graph failed ({graph_resp.status_code}): {graph_resp.text}"
        )
        body = graph_resp.json()
        assert "nodes" in body, f"Missing 'nodes' key: {body}"
        assert "links" in body, f"Missing 'links' key: {body}"
        assert isinstance(body["nodes"], list), "nodes must be a list"
        assert isinstance(body["links"], list), "links must be a list"


def test_live_static_index_html(live_server: str) -> None:
    """GET / serves the static index.html with Content-Type text/html.

    Validates that the frontend static file mount is active and the root path
    returns a valid HTML document containing the application title.

    Args:
        live_server: Pytest fixture providing the server's base URL.
    """
    resp = httpx.get(f"{live_server}/", timeout=10.0)
    assert resp.status_code == 200, f"GET / returned {resp.status_code}: {resp.text[:200]}"
    content_type = resp.headers.get("content-type", "").lower()
    assert "text/html" in content_type, f"Expected text/html content-type, got: {content_type}"
    assert "SiE-X" in resp.text, f"Expected 'SiE-X' in HTML body; got: {resp.text[:200]}"
