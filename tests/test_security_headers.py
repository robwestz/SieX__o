"""Tests for SecurityHeadersMiddleware.

Verifies that every HTTP response carries the required OWASP security headers
regardless of status code, and that the response body is not mutated.
"""

from __future__ import annotations

import pytest

sie_x_main = pytest.importorskip(
    "sie_x_graphify.main",
    reason="sie_x_graphify.main not importable — skip security-header tests",
)

from fastapi.testclient import TestClient  # noqa: E402

from sie_x_graphify.main import app  # noqa: E402

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def client() -> TestClient:
    """Return a TestClient wrapping the real app (with middleware stack intact)."""
    return TestClient(app, raise_server_exceptions=False)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

_REQUIRED_HEADERS = [
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
    "Content-Security-Policy",
    "Permissions-Policy",
]


def _assert_security_headers(response) -> None:  # type: ignore[type-arg]
    """Assert that all required security headers are present in *response*."""
    for header in _REQUIRED_HEADERS:
        assert header in response.headers, (
            f"Missing security header '{header}' on {response.status_code} response"
        )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_security_headers_on_200(client: TestClient) -> None:
    """All required headers must be present on a 200 /healthz response."""
    resp = client.get("/healthz")
    assert resp.status_code == 200
    _assert_security_headers(resp)


def test_x_content_type_options_nosniff(client: TestClient) -> None:
    """X-Content-Type-Options must be exactly 'nosniff'."""
    resp = client.get("/healthz")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"


def test_x_frame_options_deny(client: TestClient) -> None:
    """X-Frame-Options must be exactly 'DENY'."""
    resp = client.get("/healthz")
    assert resp.headers["X-Frame-Options"] == "DENY"


def test_csp_contains_default_src_self(client: TestClient) -> None:
    """Content-Security-Policy must include 'default-src 'self''."""
    resp = client.get("/healthz")
    csp = resp.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp, f"CSP missing default-src 'self': {csp!r}"


def test_csp_no_unsafe_eval(client: TestClient) -> None:
    """Content-Security-Policy must NOT include 'unsafe-eval'."""
    resp = client.get("/healthz")
    csp = resp.headers["Content-Security-Policy"]
    assert "unsafe-eval" not in csp, f"CSP must not permit unsafe-eval: {csp!r}"


def test_security_headers_on_404(client: TestClient) -> None:
    """All required headers must be present on a 404 response."""
    resp = client.get("/nonexistent-path-xyz")
    assert resp.status_code == 404
    _assert_security_headers(resp)


def test_security_headers_on_422(client: TestClient) -> None:
    """All required headers must be present on a 422 validation-error response."""
    # /api/query requires a 'q' param — omitting it triggers 422
    resp = client.get("/api/query")
    assert resp.status_code == 422
    _assert_security_headers(resp)


def test_response_body_not_mutated(client: TestClient) -> None:
    """Middleware must not alter the response body."""
    resp = client.get("/healthz")
    assert resp.json() == {"status": "ok"}, (
        f"Response body was mutated by middleware: {resp.text!r}"
    )


def test_referrer_policy_value(client: TestClient) -> None:
    """Referrer-Policy must be 'strict-origin-when-cross-origin'."""
    resp = client.get("/healthz")
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_permissions_policy_present(client: TestClient) -> None:
    """Permissions-Policy header must restrict at least geolocation and camera."""
    resp = client.get("/healthz")
    pp = resp.headers["Permissions-Policy"]
    assert "geolocation=()" in pp, f"Permissions-Policy missing geolocation=(): {pp!r}"
    assert "camera=()" in pp, f"Permissions-Policy missing camera=(): {pp!r}"
