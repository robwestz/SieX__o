"""
Extension-point contracts for SIE-X.

Defines every pluggable interface in the platform using typing.Protocol with
@runtime_checkable.  Protocols reflect what existing modules ALREADY implement
(or nearly implement) — they are NOT aspirational ideal interfaces.

Design rules
------------
- Protocols only.  No ABCs, no base-class inheritance required.
- @runtime_checkable so isinstance() checks work at module boundaries.
- Method signatures copied from the actual modules (see docstring per protocol).
- DO NOT import from heavy optional deps at module level — all imports inside
  functions are guarded with try/except.

Compliance notes are collected at the bottom in validate_existing().
"""

from __future__ import annotations

import inspect
import logging
from typing import Any, Protocol, runtime_checkable

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level registry used by register_implementation / get_implementations
# ---------------------------------------------------------------------------

_IMPLEMENTATIONS: dict[type, list[tuple[str, Any]]] = {}


# ===========================================================================
# Protocol definitions
# ===========================================================================


@runtime_checkable
class ExtractorProtocol(Protocol):
    """Any engine that extracts keywords from text.

    Complied by: SimpleSemanticEngine (sync extract only),
                 SemanticIntelligenceEngine (extract_async only — sync extract
                 wrapper missing, so partial compliance).

    SimpleSemanticEngine.extract signature:
        def extract(self, text: str, top_k: int = 10, ...) -> List[Keyword]

    SemanticIntelligenceEngine.extract_async signature:
        async def extract_async(self, text, top_k: int = 10, ...) -> ...
    """

    def extract(self, text: str, top_k: int = 10) -> list: ...
    async def extract_async(self, text: str, top_k: int = 10) -> list: ...


@runtime_checkable
class TransformerProtocol(Protocol):
    """Any domain transformer.

    Complements transformers/base.py ABC — the ABC enforces this contract
    via inheritance, but any class matching these three signatures satisfies
    the Protocol without subclassing.

    BaseTransformer.inject signature:
        def inject(self, engine) -> 'BaseTransformer'
    BaseTransformer.transform_extraction signature:
        def transform_extraction(self, keywords: List[Keyword]) -> List[Keyword]
    BaseTransformer.get_domain signature:
        def get_domain(self) -> str
    """

    def inject(self, engine: Any) -> "TransformerProtocol": ...
    def transform_extraction(self, keywords: list) -> list: ...
    def get_domain(self) -> str: ...


@runtime_checkable
class CacheProtocol(Protocol):
    """Any synchronous cache backend.

    CacheManager (cache/manager.py) is the primary satisfying class.
    Its interface is sync; it has get/set/clear but NOT delete.

    CacheManager.get  -> Optional[Any]
    CacheManager.set  -> None  (no ttl parameter)
    CacheManager.clear -> None
    delete is ABSENT in CacheManager — gap documented in validate_existing().

    FallbackCache / RedisCache use async variants — they do NOT satisfy this
    sync protocol; they satisfy AsyncCacheProtocol below.
    """

    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl: int | None = None) -> None: ...
    def delete(self, key: str) -> None: ...
    def clear(self) -> None: ...


@runtime_checkable
class AsyncCacheProtocol(Protocol):
    """Any async cache backend.

    Satisfied by RedisCache, MemcachedCache, FallbackCache in cache/redis_cache.py.

    Actual signatures from CacheBackend ABC:
        async def get(self, key: str) -> Optional[Dict[str, Any]]
        async def set(self, key: str, value: Dict[str, Any], ttl: Optional[int] = None) -> bool
        async def delete(self, key: str) -> bool
        async def clear_all(self) -> bool
        async def connect(self)
        async def disconnect(self)
    """

    async def get(self, key: str) -> Any | None: ...
    async def set(self, key: str, value: Any, ttl: int | None = None) -> bool: ...
    async def delete(self, key: str) -> bool: ...
    async def clear_all(self) -> bool: ...


@runtime_checkable
class AuditProtocol(Protocol):
    """Any audit trail provider.

    AuditManager in audit/lineage.py satisfies this via log_event and
    query_audit_logs.  The required method names below map to the real API:

    AuditManager.log_event:
        async def log_event(self, event_type, user_id=None, session_id=None,
                            resource_id=None, resource_type=None, action=None,
                            status='success', duration_ms=None, metadata=None,
                            ip_address=None, user_agent=None)
    AuditManager.query_audit_logs:
        async def query_audit_logs(self, filters, start_time=None, end_time=None,
                                   limit=100, offset=0) -> List[Dict]
    AuditManager.track_lineage:
        async def track_lineage(self, node_type, operation, input_data=None,
                                output_data=None, parent_nodes=None,
                                metadata=None) -> str

    Note: the design spec requested log_extraction / query_by_hash names —
    those do NOT exist in the current module.  This protocol uses the real names.
    """

    async def log_event(
        self,
        event_type: Any,
        user_id: str | None = None,
        resource_id: str | None = None,
        metadata: dict | None = None,
    ) -> None: ...

    async def query_audit_logs(
        self,
        filters: dict,
        limit: int = 100,
        offset: int = 0,
    ) -> list: ...

    async def track_lineage(
        self,
        node_type: str,
        operation: str,
        input_data: Any = None,
        output_data: Any = None,
        parent_nodes: list | None = None,
        metadata: dict | None = None,
    ) -> str: ...


@runtime_checkable
class MetricSinkProtocol(Protocol):
    """Any metrics / telemetry backend.

    MetricsCollector (monitoring/metrics.py) is the legacy wrapper.
    It has increment() and record() but NOT observe() or gauge().

    Real Prometheus objects (Counter/Histogram/Gauge) are NOT classes we own —
    they are library objects accessed at module level, not injected.

    MetricsCollector.increment signature:
        def increment(self, name: str, value: int = 1, tags: Optional[Dict] = None)
    MetricsCollector.record signature:
        def record(self, name: str, value: float, tags: Optional[Dict] = None)

    observe() and gauge() are ABSENT in MetricsCollector — gap documented below.
    """

    def increment(
        self, name: str, value: float = 1.0, labels: dict | None = None
    ) -> None: ...

    def observe(
        self, name: str, value: float, labels: dict | None = None
    ) -> None: ...

    def gauge(
        self, name: str, value: float, labels: dict | None = None
    ) -> None: ...


@runtime_checkable
class ExplainerProtocol(Protocol):
    """Any explainability provider.

    ExplainableExtractor in explainability/xai.py satisfies part of this.

    Real signatures:
        async def explain_extraction(self, text: str, keyword: str,
                                     detailed: bool = True) -> KeywordExplanation

    Note: the spec called for explain_keyword(keyword, text) and
    explain_extraction(keywords, text) — the actual module has a single
    explain_extraction(text, keyword) that explains one keyword at a time.
    Protocol is defined to match what the module ACTUALLY implements.
    """

    async def explain_extraction(
        self, text: str, keyword: str, detailed: bool = True
    ) -> Any: ...


@runtime_checkable
class ExportProtocol(Protocol):
    """Any export format provider.

    ExportManager in export/formats.py has static methods only (to_json,
    to_csv, to_graphml, to_embeddings).  It does NOT have a unified export()
    dispatcher or supported_formats() method — gap documented below.

    The protocol reflects the real method that is closest to a generic export:
    ExportManager.to_json(keywords, metadata=None) -> str
    """

    def to_json(self, keywords: list, metadata: dict | None = None) -> str: ...
    def to_csv(self, keywords: list) -> str: ...


@runtime_checkable
class PipelineStepProtocol(Protocol):
    """Any step in a processing pipeline.

    No existing module satisfies this directly — it represents a future
    abstraction for composable pipeline steps.

    A class satisfying this Protocol must have:
        name: str                       (class or instance attribute)
        async def execute(context) -> Any
        def validate() -> bool
    """

    name: str

    async def execute(self, context: Any) -> Any: ...
    def validate(self) -> bool: ...


# ===========================================================================
# Utility functions
# ===========================================================================


def check_compliance(obj: Any, protocol: type) -> tuple[bool, list[str]]:
    """Check if obj (class or instance) implements protocol.

    Returns (compliant, missing_methods).

    Uses both runtime isinstance() and structural inspection so that even
    classes not instantiable without heavy deps can be checked at the class
    level.

    Args:
        obj: A class or instance to check.
        protocol: A @runtime_checkable Protocol type.

    Returns:
        Tuple of (bool, list[str]).  bool is True when all required protocol
        members are present.  list contains names of missing members.
    """
    missing: list[str] = []

    # Collect protocol members (skip Protocol infrastructure names)
    _skip = frozenset(
        {
            "__abstractmethods__",
            "__annotations__",
            "__class__",
            "__dict__",
            "__doc__",
            "__init__",
            "__module__",
            "__weakref__",
            "_is_protocol",
            "_is_runtime_protocol",
            "__protocol_attrs__",
            "__callable_proto_members_only__",
            "_MutableMapping__marker",
        }
    )

    # Gather required members from the protocol
    proto_members: list[str] = []
    for name in vars(protocol):
        if name.startswith("_") and name not in {"name"}:
            continue
        if name in _skip:
            continue
        proto_members.append(name)

    # Also check __protocol_attrs__ if present (Python 3.12+)
    protocol_attrs = getattr(protocol, "__protocol_attrs__", None)
    if protocol_attrs:
        proto_members = list(set(proto_members) | set(protocol_attrs))

    # Check each member
    target = obj if inspect.isclass(obj) else type(obj)
    for member in proto_members:
        if not (hasattr(obj, member) or hasattr(target, member)):
            missing.append(member)

    compliant = len(missing) == 0
    return compliant, missing


def register_implementation(
    protocol: type, implementation: Any, name: str = ""
) -> None:
    """Register a concrete implementation for a protocol.

    Used by registry.py (future) to enable runtime discovery of all
    registered implementations for a given protocol type.

    Args:
        protocol: The Protocol class this implementation satisfies.
        implementation: A class or instance that implements the protocol.
        name: Optional human-readable name.  Defaults to class name.
    """
    if protocol not in _IMPLEMENTATIONS:
        _IMPLEMENTATIONS[protocol] = []

    label = name or getattr(implementation, "__name__", repr(implementation))
    _IMPLEMENTATIONS[protocol].append((label, implementation))
    logger.debug("Registered %s for %s", label, protocol.__name__)


def get_implementations(protocol: type) -> list[tuple[str, Any]]:
    """Get all registered implementations for a protocol.

    Args:
        protocol: The Protocol class to look up.

    Returns:
        List of (name, implementation) tuples.  Empty list if none registered.
    """
    return list(_IMPLEMENTATIONS.get(protocol, []))


# ===========================================================================
# Validate existing SIE-X modules
# ===========================================================================


def validate_existing() -> dict[str, tuple[bool, list[str]]]:
    """Check which existing SIE-X modules comply with their protocols.

    Imports are guarded — missing optional deps cause (False, ['import failed'])
    rather than hard crashes.

    Returns:
        Dict mapping module/class label to (compliant, missing_methods).
    """
    import sys
    import os

    # Ensure the parent of sie_x is on sys.path
    _sie_x_parent = "D:/"
    if _sie_x_parent not in sys.path:
        sys.path.insert(0, _sie_x_parent)

    results: dict[str, tuple[bool, list[str]]] = {}

    # --- SimpleSemanticEngine → ExtractorProtocol ---
    try:
        from sie_x.core.simple_engine import SimpleSemanticEngine
        # extract() exists; extract_async() does NOT → partial compliance
        compliant, missing = check_compliance(SimpleSemanticEngine, ExtractorProtocol)
        results["SimpleSemanticEngine:ExtractorProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["SimpleSemanticEngine:ExtractorProtocol"] = (False, [f"import failed: {exc}"])

    # --- SemanticIntelligenceEngine → ExtractorProtocol ---
    try:
        from sie_x.core.engine import SemanticIntelligenceEngine
        compliant, missing = check_compliance(SemanticIntelligenceEngine, ExtractorProtocol)
        results["SemanticIntelligenceEngine:ExtractorProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["SemanticIntelligenceEngine:ExtractorProtocol"] = (False, [f"import failed: {exc}"])

    # --- BaseTransformer → TransformerProtocol ---
    try:
        from sie_x.transformers.base import BaseTransformer
        compliant, missing = check_compliance(BaseTransformer, TransformerProtocol)
        results["BaseTransformer:TransformerProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["BaseTransformer:TransformerProtocol"] = (False, [f"import failed: {exc}"])

    # --- CacheManager → CacheProtocol ---
    try:
        from sie_x.cache.manager import CacheManager
        compliant, missing = check_compliance(CacheManager, CacheProtocol)
        results["CacheManager:CacheProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["CacheManager:CacheProtocol"] = (False, [f"import failed: {exc}"])

    # --- FallbackCache → AsyncCacheProtocol ---
    try:
        from sie_x.cache.redis_cache import FallbackCache
        compliant, missing = check_compliance(FallbackCache, AsyncCacheProtocol)
        results["FallbackCache:AsyncCacheProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["FallbackCache:AsyncCacheProtocol"] = (False, [f"import failed: {exc}"])

    # --- AuditManager → AuditProtocol ---
    try:
        from sie_x.audit.lineage import AuditManager
        compliant, missing = check_compliance(AuditManager, AuditProtocol)
        results["AuditManager:AuditProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["AuditManager:AuditProtocol"] = (False, [f"import failed: {exc}"])

    # --- MetricsCollector → MetricSinkProtocol ---
    try:
        from sie_x.monitoring.metrics import MetricsCollector
        compliant, missing = check_compliance(MetricsCollector, MetricSinkProtocol)
        results["MetricsCollector:MetricSinkProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["MetricsCollector:MetricSinkProtocol"] = (False, [f"import failed: {exc}"])

    # --- ExplainableExtractor → ExplainerProtocol ---
    try:
        from sie_x.explainability.xai import ExplainableExtractor
        compliant, missing = check_compliance(ExplainableExtractor, ExplainerProtocol)
        results["ExplainableExtractor:ExplainerProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["ExplainableExtractor:ExplainerProtocol"] = (False, [f"import failed: {exc}"])

    # --- ExportManager → ExportProtocol ---
    try:
        from sie_x.export.formats import ExportManager
        compliant, missing = check_compliance(ExportManager, ExportProtocol)
        results["ExportManager:ExportProtocol"] = (compliant, missing)
    except ImportError as exc:
        results["ExportManager:ExportProtocol"] = (False, [f"import failed: {exc}"])

    return results


# ===========================================================================
# Self-registration of known implementations (optional — used by future registry)
# ===========================================================================

def _auto_register() -> None:
    """Register known implementations discovered at import time.

    Failures are silently logged so contracts.py remains importable even when
    optional ML deps are absent.
    """
    import sys
    if "D:/" not in sys.path:
        sys.path.insert(0, "D:/")

    _registrations = [
        ("sie_x.core.simple_engine", "SimpleSemanticEngine", ExtractorProtocol),
        ("sie_x.transformers.base", "BaseTransformer", TransformerProtocol),
        ("sie_x.cache.manager", "CacheManager", CacheProtocol),
        ("sie_x.cache.redis_cache", "FallbackCache", AsyncCacheProtocol),
        ("sie_x.audit.lineage", "AuditManager", AuditProtocol),
        ("sie_x.monitoring.metrics", "MetricsCollector", MetricSinkProtocol),
        ("sie_x.export.formats", "ExportManager", ExportProtocol),
    ]

    for module_path, class_name, protocol in _registrations:
        try:
            import importlib
            mod = importlib.import_module(module_path)
            cls = getattr(mod, class_name)
            register_implementation(protocol, cls, class_name)
        except Exception as exc:
            logger.debug("Auto-register skipped %s.%s: %s", module_path, class_name, exc)


_auto_register()


# ===========================================================================
# AdapterProtocol — added with the adapter pattern (2026-04-15)
# ===========================================================================

@runtime_checkable
class AdapterProtocol(Protocol):
    """Any domain adapter that converts a PipelineResult into domain output.

    Satisfied by any BaseAdapter subclass in sie_x.adapters.

    Real signatures (from adapters/base.py):
        def get_domain(self) -> str
        def adapt(self, result, context: dict = {}) -> AdapterOutput
        def get_smart_constraints(self, result, **kwargs) -> dict

    Note: AdapterOutput is not imported here to keep contracts.py free of
    adapter-layer dependencies.  The return type is typed as Any.
    """

    def get_domain(self) -> str: ...
    def adapt(self, result: Any, context: dict) -> Any: ...
    def get_smart_constraints(self, result: Any, **kwargs: Any) -> dict: ...
