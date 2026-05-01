"""
SIE-X ServiceRegistry — unified service registry for the platform.

Tracks all active SIE-X components, provides protocol-compliance checking,
health probing, auto-discovery, and a JSON-serialisable snapshot.

Usage::

    import sys; sys.path.insert(0, "D:/")
    from sie_x.core.registry import get_registry

    r = get_registry()
    r.auto_discover()
    print(r.status_summary())

Design
------
- Singleton (like config) — use get_registry() / reset_registry()
- All auto_discover imports are lazy (try/except) — never crashes on missing deps
- health_check() runs validators + per-component probes; never raises
- describe() / to_dict() are safe for LLM consumption and JSON serialisation
"""

from __future__ import annotations

import importlib
import logging
import sys
import time
from typing import Any

logger = logging.getLogger(__name__)

# Ensure D:/ is on path (same pattern as contracts.py / config.py)
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")


# ---------------------------------------------------------------------------
# Protocol imports — contracts.py is always available (no heavy deps)
# ---------------------------------------------------------------------------

from sie_x.core.contracts import (  # noqa: E402
    AsyncCacheProtocol,
    AuditProtocol,
    CacheProtocol,
    ExplainerProtocol,
    ExportProtocol,
    ExtractorProtocol,
    MetricSinkProtocol,
    TransformerProtocol,
    check_compliance,
)

# ---------------------------------------------------------------------------
# ServiceRegistry
# ---------------------------------------------------------------------------


class ServiceRegistry:
    """Central registry tracking all active SIE-X components.

    Singleton — obtain via ``get_registry()``.
    """

    _instance: ServiceRegistry | None = None

    # ------------------------------------------------------------------
    # Singleton constructor
    # ------------------------------------------------------------------

    def __new__(cls) -> ServiceRegistry:
        if cls._instance is None:
            inst = super().__new__(cls)
            inst._init()
            cls._instance = inst
        return cls._instance

    def _init(self) -> None:
        # {protocol_type: {name: instance}}
        self._store: dict[type, dict[str, Any]] = {}
        # Discovery log — records what was tried and why it succeeded/failed
        self._discovery_log: list[dict] = []
        # Timestamp of last auto_discover call
        self._last_discover: float | None = None

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, protocol_type: type, name: str, instance: Any) -> None:
        """Register *instance* under *protocol_type* and *name*.

        Args:
            protocol_type: A Protocol class from contracts.py.
            name: Human-readable identifier (e.g. ``"SimpleSemanticEngine"``).
            instance: A class or instantiated object.
        """
        if protocol_type not in self._store:
            self._store[protocol_type] = {}
        self._store[protocol_type][name] = instance
        logger.debug("Registry: registered %s as %s", name, protocol_type.__name__)

    def unregister(self, protocol_type: type, name: str) -> None:
        """Remove *name* from the *protocol_type* bucket. No-op if absent."""
        bucket = self._store.get(protocol_type)
        if bucket is not None:
            bucket.pop(name, None)

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------

    def get(self, protocol_type: type, name: str = "") -> Any | None:
        """Return the first matching component or None.

        If *name* is empty, returns the first registered component for the
        protocol (alphabetical order).
        """
        bucket = self._store.get(protocol_type, {})
        if not bucket:
            return None
        if name:
            return bucket.get(name)
        return next(
            iter(sorted(bucket.values(), key=lambda v: getattr(v, "__name__", repr(v)))), None
        )

    def get_all(self, protocol_type: type) -> dict[str, Any]:
        """Return all registered components for *protocol_type*."""
        return dict(self._store.get(protocol_type, {}))

    def list_registered(self) -> dict[str, list[str]]:
        """Return ``{protocol_name: [impl_names]}`` for every registered protocol."""
        result: dict[str, list[str]] = {}
        for proto, bucket in self._store.items():
            result[proto.__name__] = sorted(bucket.keys())
        return result

    # ------------------------------------------------------------------
    # Health
    # ------------------------------------------------------------------

    def health_check(self) -> dict[str, dict]:
        """Run validators + per-component probes.

        Returns
        -------
        dict
            ``{component_name: {name, protocol, status, detail}}``
            where ``status`` is one of ``"healthy" | "degraded" | "unavailable"``.
        """
        results: dict[str, dict] = {}

        # --- Core health validators ---
        try:
            from sie_x.health.validators import run_all

            validator_results = run_all()
            failed = [k for k, v in validator_results.items() if not v.get("passed")]
            core_status = "healthy" if not failed else "degraded"
            core_detail = None if not failed else f"validators failed: {', '.join(failed)}"
            results["_core_validators"] = {
                "name": "_core_validators",
                "protocol": "health.validators",
                "status": core_status,
                "detail": core_detail,
                "validators": validator_results,
            }
        except Exception as exc:
            results["_core_validators"] = {
                "name": "_core_validators",
                "protocol": "health.validators",
                "status": "unavailable",
                "detail": str(exc),
            }

        # --- Per-component probes ---
        for proto, bucket in self._store.items():
            for name, component in bucket.items():
                entry = {
                    "name": name,
                    "protocol": proto.__name__,
                    "status": "healthy",
                    "detail": None,
                }
                try:
                    entry = self._probe_component(name, proto, component, entry)
                except Exception as exc:
                    entry["status"] = "degraded"
                    entry["detail"] = f"probe error: {exc}"
                results[name] = entry

        return results

    def _probe_component(
        self,
        name: str,
        proto: type,
        component: Any,
        entry: dict,
    ) -> dict:
        """Run a lightweight probe appropriate for the protocol type."""

        # Verify structural compliance first
        compliant, missing = check_compliance(component, proto)
        if not compliant:
            entry["status"] = "degraded"
            entry["detail"] = f"missing protocol members: {missing}"
            return entry

        # Protocol-specific lightweight probes
        if proto is CacheProtocol:
            try:
                component.get("__health__")
                entry["detail"] = "get probe ok"
            except Exception as exc:
                entry["status"] = "degraded"
                entry["detail"] = f"cache.get probe failed: {exc}"

        elif proto is ExtractorProtocol:
            # Just check the class is importable and has the method — no extraction
            has_extract = callable(getattr(component, "extract", None)) or callable(
                getattr(type(component), "extract", None)
            )
            if not has_extract:
                entry["status"] = "degraded"
                entry["detail"] = "extract() not callable"

        elif proto is MetricSinkProtocol:
            # MetricsCollector — check increment is callable
            if not callable(getattr(component, "increment", None)):
                entry["status"] = "degraded"
                entry["detail"] = "increment() not callable"

        elif proto is TransformerProtocol:
            try:
                domain = component.get_domain() if not isinstance(component, type) else "class"
                entry["detail"] = f"domain={domain!r}"
            except Exception as exc:
                entry["status"] = "degraded"
                entry["detail"] = f"get_domain() failed: {exc}"

        return entry

    # ------------------------------------------------------------------
    # Status summary
    # ------------------------------------------------------------------

    def status_summary(self) -> str:
        """Return a human-readable multi-line status string.

        Example output::

            SIE-X Registry — 4 components
              engine:        SimpleSemanticEngine  [healthy]
              cache:         CacheManager          [healthy]
              audit:         AuditManager          [degraded: no DB configured]
              telemetry:     MetricsCollector      [unavailable: prometheus_client missing]
        """
        health = self.health_check()

        # Count real components (skip _core_validators meta entry)
        real = {k: v for k, v in health.items() if not k.startswith("_")}
        total = len(real)

        lines = [f"SIE-X Registry — {total} component{'s' if total != 1 else ''}"]

        # Determine label width for alignment
        max_label = max((len(v.get("protocol", "")) for v in real.values()), default=10)

        for comp_name, info in sorted(real.items()):
            proto_label = info.get("protocol", "unknown")
            status = info.get("status", "unknown")
            detail = info.get("detail")

            status_str = f"[{status}]"
            if detail:
                status_str = f"[{status}: {detail}]"

            label = proto_label.replace("Protocol", "").lower()
            lines.append(f"  {label:<{max_label + 2}}  {comp_name:<32}  {status_str}")

        # Core validator summary
        core = health.get("_core_validators", {})
        if core:
            cv_status = core.get("status", "unknown")
            cv_detail = core.get("detail") or "all passed"
            lines.append(
                f"  {'validators':<{max_label + 2}}  {'health.validators':<32}  [{cv_status}: {cv_detail}]"
            )

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    def describe(self) -> str:
        """Full registry state, suitable for LLM consumption."""
        lines = ["# SIE-X ServiceRegistry\n"]

        registered = self.list_registered()
        if not registered:
            lines.append("No components registered.")
        else:
            lines.append(f"Registered protocols ({len(registered)}):\n")
            for proto_name, impl_names in sorted(registered.items()):
                lines.append(f"  {proto_name}:")
                for impl in impl_names:
                    lines.append(f"    - {impl}")

        if self._discovery_log:
            lines.append("\nDiscovery log (last auto_discover):\n")
            for entry in self._discovery_log[-20:]:  # cap at 20 lines
                status_marker = "OK" if entry.get("registered") else "SKIP"
                lines.append(
                    f"  [{status_marker}] {entry['module']}.{entry['class']}"
                    + (f" — {entry['reason']}" if entry.get("reason") else "")
                )

        lines.append(f"\nLast auto_discover: {self._last_discover or 'never'}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Return a JSON-serialisable snapshot of the registry."""
        registered: dict[str, list[str]] = {}
        for proto, bucket in self._store.items():
            registered[proto.__name__] = sorted(bucket.keys())

        health = self.health_check()
        # Strip non-serialisable validator sub-dicts
        health_clean: dict[str, dict] = {}
        for k, v in health.items():
            entry = {kk: vv for kk, vv in v.items() if kk != "validators"}
            health_clean[k] = entry

        return {
            "registered": registered,
            "health": health_clean,
            "discovery_log_count": len(self._discovery_log),
            "last_discover": self._last_discover,
        }

    # ------------------------------------------------------------------
    # Auto-discovery
    # ------------------------------------------------------------------

    def auto_discover(self) -> None:
        """Scan known SIE-X modules and register compliant instances.

        Import failures (missing optional deps) are silently logged to
        ``self._discovery_log`` — this method never raises.

        Discovery map
        -------------
        Module path → (class_name, Protocol)
        """
        self._discovery_log = []  # reset each run

        _candidates: list[tuple[str, str, type]] = [
            # (module_path, class_name, Protocol)
            ("sie_x.core.simple_engine", "SimpleSemanticEngine", ExtractorProtocol),
            ("sie_x.core.engine", "SemanticIntelligenceEngine", ExtractorProtocol),
            ("sie_x.cache.manager", "CacheManager", CacheProtocol),
            ("sie_x.cache.redis_cache", "FallbackCache", AsyncCacheProtocol),
            ("sie_x.audit.lineage", "AuditManager", AuditProtocol),
            ("sie_x.monitoring.metrics", "MetricsCollector", MetricSinkProtocol),
            ("sie_x.explainability.xai", "ExplainableExtractor", ExplainerProtocol),
            ("sie_x.export.formats", "ExportManager", ExportProtocol),
            ("sie_x.cross_lingual.attribution", "CrossLingualAttributor", ExplainerProtocol),
            ("sie_x.testing.ab_framework", "ABTestingFramework", MetricSinkProtocol),
            ("sie_x.transformers.base", "BaseTransformer", TransformerProtocol),
        ]

        for module_path, class_name, protocol in _candidates:
            log_entry: dict = {
                "module": module_path,
                "class": class_name,
                "protocol": protocol.__name__,
                "registered": False,
                "reason": None,
            }

            try:
                mod = importlib.import_module(module_path)
                cls = getattr(mod, class_name, None)
                if cls is None:
                    log_entry["reason"] = f"class {class_name!r} not found in module"
                    self._discovery_log.append(log_entry)
                    continue

                compliant, missing = check_compliance(cls, protocol)
                if not compliant:
                    log_entry["reason"] = f"non-compliant: missing {missing}"
                    self._discovery_log.append(log_entry)
                    logger.debug(
                        "auto_discover: %s.%s non-compliant with %s: %s",
                        module_path,
                        class_name,
                        protocol.__name__,
                        missing,
                    )
                    continue

                # Try to get a singleton instance for cache-like or utility classes;
                # otherwise register the class itself (avoids heavy __init__ side-effects)
                instance = cls
                if hasattr(cls, "get_instance") and callable(cls.get_instance):
                    try:
                        instance = cls.get_instance()
                    except Exception:
                        pass
                elif module_path in (
                    "sie_x.cache.manager",
                    "sie_x.export.formats",
                ):
                    # These classes are safe to instantiate with no args
                    try:
                        instance = cls()
                    except Exception:
                        pass

                self.register(protocol, class_name, instance)
                log_entry["registered"] = True
                logger.info(
                    "auto_discover: registered %s.%s → %s",
                    module_path,
                    class_name,
                    protocol.__name__,
                )

            except ImportError as exc:
                log_entry["reason"] = f"ImportError: {exc}"
                logger.debug(
                    "auto_discover: skipping %s.%s — %s",
                    module_path,
                    class_name,
                    exc,
                )
            except Exception as exc:
                log_entry["reason"] = f"{type(exc).__name__}: {exc}"
                logger.warning(
                    "auto_discover: unexpected error for %s.%s — %s",
                    module_path,
                    class_name,
                    exc,
                )

            self._discovery_log.append(log_entry)

        self._last_discover = time.time()
        registered_count = sum(1 for e in self._discovery_log if e["registered"])
        skipped_count = len(self._discovery_log) - registered_count
        logger.info(
            "auto_discover complete: %d registered, %d skipped",
            registered_count,
            skipped_count,
        )


# ---------------------------------------------------------------------------
# Module-level convenience
# ---------------------------------------------------------------------------


def get_registry() -> ServiceRegistry:
    """Return the global ServiceRegistry singleton."""
    return ServiceRegistry()


def reset_registry() -> None:
    """Destroy the singleton — use in tests only."""
    ServiceRegistry._instance = None
