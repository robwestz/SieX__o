"""Security headers middleware for the SiE_Xo FastAPI application.

Injects OWASP-recommended HTTP security response headers on every response.
Registered in main.py via ``app.add_middleware(SecurityHeadersMiddleware)``
*before* any auth middleware so headers are always emitted regardless of
authentication outcome.

Notes on CSP:
- ``'unsafe-inline'`` for ``script-src`` is required by the embedded
  Cytoscape.js UI (T20) which ships inline ``<script>`` blocks.  ``unsafe-eval``
  is intentionally omitted — no dynamic code evaluation is needed, and
  permitting it would widen the XSS attack surface significantly.
- ``'unsafe-inline'`` for ``style-src`` is required because static/index.html
  uses inline ``style="..."`` attributes on several elements.
"""

from __future__ import annotations

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Header values
# ---------------------------------------------------------------------------

_CSP = (
    "default-src 'self'; "
    # 'unsafe-inline' needed for Cytoscape.js inline scripts (T20).
    # 'unsafe-eval' is intentionally excluded — see module docstring.
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'"
)

_SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": _CSP,
    "Permissions-Policy": "geolocation=(), camera=()",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Append OWASP security headers to every HTTP response.

    Headers are set *after* ``call_next`` so application code cannot
    accidentally override them by setting the same header name earlier in
    the response lifecycle.

    Args:
        app: The ASGI application to wrap.

    Returns:
        Each response will carry the full set of security headers defined in
        ``_SECURITY_HEADERS``.

    Raises:
        No exceptions are raised by this middleware; any error propagates
        from the wrapped application unchanged.
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        """Process the request and inject security headers into the response.

        Args:
            request: The incoming HTTP request.
            call_next: Callable that invokes the next middleware / route handler.

        Returns:
            The original response with security headers appended.
        """
        response: Response = await call_next(request)
        for header, value in _SECURITY_HEADERS.items():
            response.headers[header] = value
        _log.debug(
            "security_headers injected path=%s status=%d",
            request.url.path,
            response.status_code,
        )
        return response
