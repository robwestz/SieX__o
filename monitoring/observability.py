"""
Production observability: structured logging + OpenTelemetry tracing.

Prometheus metrics are imported from monitoring.metrics (single canonical
source) — never redefined here.

Graceful fallback:
- structlog absent  → stdlib logging
- opentelemetry absent → no-op tracer
- prometheus_client absent → no-op counters (from metrics.py)
"""

import time
import logging
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass
from datetime import datetime
from contextlib import asynccontextmanager

# ---------------------------------------------------------------------------
# Structured logging — optional structlog, fallback to stdlib
# ---------------------------------------------------------------------------
try:
    import structlog

    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    def _get_logger():
        return structlog.get_logger()

    _STRUCTLOG_AVAILABLE = True

except ImportError:
    _STRUCTLOG_AVAILABLE = False

    class _StdlibAdapter:
        """Thin adapter so call sites don't need to change."""
        def __init__(self):
            self._log = logging.getLogger("sie_x.observability")

        def info(self, event, **kw):
            self._log.info("%s %s", event, kw)

        def debug(self, event, **kw):
            self._log.debug("%s %s", event, kw)

        def error(self, event, **kw):
            self._log.error("%s %s", event, kw, exc_info=kw.get("exc_info"))

    def _get_logger():
        return _StdlibAdapter()


# ---------------------------------------------------------------------------
# OpenTelemetry — optional; no-op tracer if absent
# ---------------------------------------------------------------------------
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    _provider = TracerProvider()
    trace.set_tracer_provider(_provider)

    # OTLP exporter — optional; skip silently if grpc libs missing
    try:
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        _otlp = OTLPSpanExporter(endpoint="localhost:4317", insecure=True)
        _provider.add_span_processor(BatchSpanProcessor(_otlp))
    except Exception:
        pass  # No gRPC endpoint configured — traces go nowhere, that is fine

    tracer = trace.get_tracer("sie_x")
    _OTEL_AVAILABLE = True

except ImportError:
    _OTEL_AVAILABLE = False

    class _NoOpSpan:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def set_status(self, *a): pass
        def record_exception(self, *a): pass

    class _NoOpTracer:
        def start_as_current_span(self, name, **kw):
            return _NoOpSpan()

    tracer = _NoOpTracer()


# ---------------------------------------------------------------------------
# Import canonical Prometheus metrics from metrics.py
# (NEVER redefine counters here — that caused the registration collision)
# ---------------------------------------------------------------------------
from .metrics import (
    EXTRACTION_TOTAL,
    EXTRACTION_DURATION,
    ACTIVE_OPERATIONS,
    CACHE_HITS,
    CACHE_MISSES,
    CACHE_SIZE,
)


# ---------------------------------------------------------------------------
# Core classes
# ---------------------------------------------------------------------------

@dataclass
class OperationContext:
    """Context object yielded to callers inside track_operation."""
    operation_id: str
    operation_type: str
    start_time: float
    metadata: Dict[str, Any]

    def duration(self) -> float:
        return time.time() - self.start_time


class ObservabilityManager:
    """Central observability management.

    Usage (in FastAPI lifespan or startup hook):
        obs = ObservabilityManager()

    Usage (around an extraction):
        async with obs.track_operation("extraction", op_id, mode="fast"):
            result = await engine.extract_async(text)
    """

    def __init__(self):
        self.logger = _get_logger()
        self._contexts: Dict[str, OperationContext] = {}

    @asynccontextmanager
    async def track_operation(
        self,
        operation_type: str,
        operation_id: str,
        **metadata,
    ):
        """Track an operation with full observability.

        Fires:
        - ACTIVE_OPERATIONS gauge (inc on entry, dec on exit)
        - EXTRACTION_TOTAL counter (mode + status label)
        - EXTRACTION_DURATION histogram (mode + size category)
        - OpenTelemetry span (if otel available)
        - Structured log events (start / complete / error)
        """
        context = OperationContext(
            operation_id=operation_id,
            operation_type=operation_type,
            start_time=time.time(),
            metadata=metadata,
        )
        self._contexts[operation_id] = context

        ACTIVE_OPERATIONS.labels(operation_type=operation_type).inc()

        with tracer.start_as_current_span(operation_type, attributes=metadata) as span:
            try:
                self.logger.info(
                    "operation_started",
                    operation_id=operation_id,
                    operation_type=operation_type,
                    **metadata,
                )

                yield context

                EXTRACTION_TOTAL.labels(
                    mode=metadata.get("mode", "unknown"),
                    status="success",
                ).inc()
                span.set_status(
                    trace.Status(trace.StatusCode.OK)
                    if _OTEL_AVAILABLE
                    else None
                )

            except Exception as exc:
                EXTRACTION_TOTAL.labels(
                    mode=metadata.get("mode", "unknown"),
                    status="error",
                ).inc()

                self.logger.error(
                    "operation_failed",
                    operation_id=operation_id,
                    operation_type=operation_type,
                    error=str(exc),
                    error_type=type(exc).__name__,
                    duration=context.duration(),
                    exc_info=True,
                    **metadata,
                )

                if _OTEL_AVAILABLE:
                    span.record_exception(exc)
                    span.set_status(
                        trace.Status(trace.StatusCode.ERROR, str(exc))
                    )
                raise

            finally:
                ACTIVE_OPERATIONS.labels(operation_type=operation_type).dec()

                duration = context.duration()
                doc_size = metadata.get("document_size", 0)
                size_category = self._categorize_size(doc_size)

                EXTRACTION_DURATION.labels(
                    mode=metadata.get("mode", "unknown"),
                    document_size_category=size_category,
                ).observe(duration)

                self.logger.info(
                    "operation_completed",
                    operation_id=operation_id,
                    operation_type=operation_type,
                    duration=duration,
                    **metadata,
                )

                self._contexts.pop(operation_id, None)

    # ------------------------------------------------------------------

    def _categorize_size(self, size: int) -> str:
        if size < 1000:
            return "small"
        elif size < 10000:
            return "medium"
        elif size < 100000:
            return "large"
        return "xlarge"

    def log_cache_event(self, event_type: str, key: str, size: Optional[int] = None):
        if event_type == "hit":
            CACHE_HITS.inc()
            self.logger.debug("cache_hit", key=key)
        elif event_type == "miss":
            CACHE_MISSES.inc()
            self.logger.debug("cache_miss", key=key)
        if size is not None:
            CACHE_SIZE.set(size)

    def record_model_info(self, model_name: str, version: str, **info):
        """Log model info (Prometheus Info metric absent without prometheus_client)."""
        self.logger.info(
            "model_info",
            model_name=model_name,
            version=version,
            **info,
        )


# ---------------------------------------------------------------------------
# PerformanceMonitor (retained for compatibility)
# ---------------------------------------------------------------------------

class PerformanceMonitor:
    """Measure raw latency of async operations."""

    def __init__(self):
        self.metrics: Dict[str, Any] = {}

    async def measure_latency(self, operation: Callable, *args, **kwargs):
        start = time.perf_counter()
        try:
            result = await operation(*args, **kwargs)
            latency = time.perf_counter() - start
            self.metrics[operation.__name__] = {
                "latency": latency,
                "timestamp": datetime.utcnow().isoformat(),
                "success": True,
            }
            return result
        except Exception as exc:
            latency = time.perf_counter() - start
            self.metrics[operation.__name__] = {
                "latency": latency,
                "timestamp": datetime.utcnow().isoformat(),
                "success": False,
                "error": str(exc),
            }
            raise


# Module-level singleton — imported by minimal_server
observability_manager = ObservabilityManager()
