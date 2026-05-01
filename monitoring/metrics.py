"""
Metrics collection for SIE-X monitoring and observability.
Uses prometheus_client for standard metric exposition.

Graceful fallback: if prometheus_client is not installed, all metrics
become no-op objects and the /metrics endpoint returns a 503.
"""

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

# ---------------------------------------------------------------------------
# No-op stubs — used when prometheus_client is not installed
# ---------------------------------------------------------------------------


class _NoOpCounter:
    def labels(self, **kw):
        return self

    def inc(self, amount=1):
        pass


class _NoOpHistogram:
    def labels(self, **kw):
        return self

    def observe(self, value):
        pass


class _NoOpGauge:
    def labels(self, **kw):
        return self

    def inc(self, amount=1):
        pass

    def dec(self, amount=1):
        pass

    def set(self, value):
        pass


class _NoOpInfo:
    def info(self, val):
        pass


def _noop_asgi_app():
    async def _503(scope, receive, send):
        if scope["type"] == "http":
            await send({"type": "http.response.start", "status": 503, "headers": []})
            await send({"type": "http.response.body", "body": b"prometheus_client not installed"})

    return _503


# ---------------------------------------------------------------------------
# Prometheus import — lazy, with fallback
# ---------------------------------------------------------------------------

try:
    from prometheus_client import Counter, Gauge, Histogram, Info
    from prometheus_client import make_asgi_app as _make_asgi_app

    _PROMETHEUS_AVAILABLE = True
except ImportError:
    Counter = _NoOpCounter  # type: ignore[misc,assignment]
    Histogram = _NoOpHistogram  # type: ignore[misc,assignment]
    Gauge = _NoOpGauge  # type: ignore[misc,assignment]
    Info = _NoOpInfo  # type: ignore[misc,assignment]
    _PROMETHEUS_AVAILABLE = False


def get_metrics_app():
    """Returns an ASGI app to serve metrics (or a 503 if prometheus is absent)."""
    if _PROMETHEUS_AVAILABLE:
        from prometheus_client import make_asgi_app

        return make_asgi_app()
    return _noop_asgi_app()


# ---------------------------------------------------------------------------
# Canonical Prometheus metric definitions
# (observability.py imports from here — never re-defines)
# ---------------------------------------------------------------------------

# --- HTTP / API layer ---
REQUESTS_TOTAL = (
    Counter(
        "sie_x_requests_total",
        "Total number of requests processed",
        ["method", "endpoint", "status"],
    )
    if _PROMETHEUS_AVAILABLE
    else _NoOpCounter()
)

REQUEST_LATENCY = (
    Histogram(
        "sie_x_request_duration_seconds", "Request latency in seconds", ["method", "endpoint"]
    )
    if _PROMETHEUS_AVAILABLE
    else _NoOpHistogram()
)

ACTIVE_REQUESTS = (
    Gauge("sie_x_active_requests", "Number of requests currently being processed")
    if _PROMETHEUS_AVAILABLE
    else _NoOpGauge()
)

ERRORS_TOTAL = (
    Counter("sie_x_errors_total", "Total number of errors", ["type"])
    if _PROMETHEUS_AVAILABLE
    else _NoOpCounter()
)

KEYWORDS_EXTRACTED = (
    Counter("sie_x_keywords_extracted_total", "Total number of keywords extracted")
    if _PROMETHEUS_AVAILABLE
    else _NoOpCounter()
)

# --- Engine layer ---
EXTRACTION_TOTAL = (
    Counter("sie_x_extractions_total", "Total number of extraction operations", ["mode", "status"])
    if _PROMETHEUS_AVAILABLE
    else _NoOpCounter()
)

EXTRACTION_DURATION = (
    Histogram(
        "sie_x_extraction_duration_seconds",
        "Duration of extraction operations in seconds",
        ["mode", "document_size_category"],
    )
    if _PROMETHEUS_AVAILABLE
    else _NoOpHistogram()
)

ACTIVE_OPERATIONS = (
    Gauge("sie_x_active_operations", "Number of active operations", ["operation_type"])
    if _PROMETHEUS_AVAILABLE
    else _NoOpGauge()
)

# --- Cache layer ---
CACHE_HITS = (
    Counter("sie_x_cache_hits_total", "Cache hits") if _PROMETHEUS_AVAILABLE else _NoOpCounter()
)

CACHE_MISSES = (
    Counter("sie_x_cache_misses_total", "Cache misses") if _PROMETHEUS_AVAILABLE else _NoOpCounter()
)

CACHE_SIZE = (
    Gauge("sie_x_cache_size_bytes", "Current cache size in bytes")
    if _PROMETHEUS_AVAILABLE
    else _NoOpGauge()
)

# --- Model info ---
MODEL_INFO = (
    Gauge("sie_x_model_info", "Information about loaded models", ["model_name", "spacy_model"])
    if _PROMETHEUS_AVAILABLE
    else _NoOpGauge()
)


# ---------------------------------------------------------------------------
# Legacy wrapper (kept for backward compat — engine.py uses MetricsCollector)
# ---------------------------------------------------------------------------


@dataclass
class Metric:
    """Single metric data point."""

    name: str
    value: float
    timestamp: datetime = field(default_factory=datetime.now)
    tags: dict[str, str] = field(default_factory=dict)


class MetricsCollector:
    """Legacy wrapper — delegates to Prometheus counters where applicable."""

    def __init__(self):
        self.start_time = datetime.now()
        self._timers: dict[str, float] = {}

    def increment(self, name: str, value: int = 1, tags: dict[str, str] | None = None):
        pass  # Prometheus counters handle this directly

    def record(self, name: str, value: float, tags: dict[str, str] | None = None):
        pass

    def start_timer(self, name: str):
        self._timers[name] = time.time()

    def end_timer(self, name: str) -> float:
        if name in self._timers:
            duration = time.time() - self._timers[name]
            del self._timers[name]
            return duration
        return 0.0

    def get_stats(self) -> dict[str, Any]:
        return {
            "uptime_seconds": (datetime.now() - self.start_time).total_seconds(),
            "prometheus_available": _PROMETHEUS_AVAILABLE,
        }


_global_metrics = MetricsCollector()


def get_metrics() -> MetricsCollector:
    """Get the global metrics collector."""
    return _global_metrics
