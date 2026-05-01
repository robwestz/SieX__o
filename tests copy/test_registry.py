"""
test_registry.py — tests for sie_x.core.registry

Covers: get_registry singleton, reset_registry, register/get round-trip,
        list_registered, auto_discover (smoke), health_check, status_summary.
"""

import sys
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")

import pytest

from sie_x.core.registry import ServiceRegistry, get_registry, reset_registry
from sie_x.core.contracts import ExtractorProtocol, TransformerProtocol, CacheProtocol


# ---------------------------------------------------------------------------
# Helpers — lightweight mock components
# ---------------------------------------------------------------------------

class _MockExtractor:
    def extract(self, text: str, top_k: int = 10) -> list:
        return []
    async def extract_async(self, text: str, top_k: int = 10) -> list:
        return []

class _MockTransformer:
    def inject(self, engine) -> "_MockTransformer":
        return self
    def transform_extraction(self, keywords: list) -> list:
        return keywords
    def get_domain(self) -> str:
        return "mock-domain"

class _MockCache:
    def get(self, key: str):
        return None
    def set(self, key: str, value, ttl=None) -> None:
        pass
    def delete(self, key: str) -> None:
        pass
    def clear(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Singleton
# ---------------------------------------------------------------------------

class TestSingleton:
    def test_get_registry_returns_service_registry(self, clean_registry):
        r = get_registry()
        assert isinstance(r, ServiceRegistry)

    def test_get_registry_returns_same_instance(self, clean_registry):
        r1 = get_registry()
        r2 = get_registry()
        assert r1 is r2

    def test_reset_registry_clears_singleton(self, clean_registry):
        r1 = get_registry()
        reset_registry()
        r2 = get_registry()
        assert r1 is not r2

    def test_reset_registry_is_idempotent(self, clean_registry):
        reset_registry()
        reset_registry()
        r = get_registry()
        assert isinstance(r, ServiceRegistry)


# ---------------------------------------------------------------------------
# register / get
# ---------------------------------------------------------------------------

class TestRegisterGet:
    def test_register_and_get_round_trip(self, clean_registry):
        r = get_registry()
        engine = _MockExtractor()
        r.register(ExtractorProtocol, "TestEngine", engine)
        retrieved = r.get(ExtractorProtocol, "TestEngine")
        assert retrieved is engine

    def test_get_nonexistent_returns_none(self, clean_registry):
        r = get_registry()
        assert r.get(ExtractorProtocol, "NoSuchEngine") is None

    def test_get_without_name_returns_first_registered(self, clean_registry):
        r = get_registry()
        engine = _MockExtractor()
        r.register(ExtractorProtocol, "AlphaEngine", engine)
        result = r.get(ExtractorProtocol)
        assert result is engine

    def test_get_for_unregistered_protocol_returns_none(self, clean_registry):
        r = get_registry()
        result = r.get(CacheProtocol)
        assert result is None

    def test_register_multiple_protocols(self, clean_registry):
        r = get_registry()
        ext = _MockExtractor()
        trx = _MockTransformer()
        r.register(ExtractorProtocol, "Ext", ext)
        r.register(TransformerProtocol, "Trx", trx)
        assert r.get(ExtractorProtocol, "Ext") is ext
        assert r.get(TransformerProtocol, "Trx") is trx

    def test_unregister_removes_component(self, clean_registry):
        r = get_registry()
        engine = _MockExtractor()
        r.register(ExtractorProtocol, "ToRemove", engine)
        r.unregister(ExtractorProtocol, "ToRemove")
        assert r.get(ExtractorProtocol, "ToRemove") is None

    def test_unregister_nonexistent_is_noop(self, clean_registry):
        r = get_registry()
        r.unregister(ExtractorProtocol, "Ghost")  # must not raise

    def test_get_all_returns_all_registered_for_protocol(self, clean_registry):
        r = get_registry()
        e1 = _MockExtractor()
        e2 = _MockExtractor()
        r.register(ExtractorProtocol, "E1", e1)
        r.register(ExtractorProtocol, "E2", e2)
        all_extractors = r.get_all(ExtractorProtocol)
        assert "E1" in all_extractors
        assert "E2" in all_extractors


# ---------------------------------------------------------------------------
# list_registered
# ---------------------------------------------------------------------------

class TestListRegistered:
    def test_list_registered_empty_on_fresh_registry(self, clean_registry):
        r = get_registry()
        listed = r.list_registered()
        assert isinstance(listed, dict)

    def test_list_registered_shows_registered_protocol(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "MyEngine", _MockExtractor())
        listed = r.list_registered()
        assert "ExtractorProtocol" in listed

    def test_list_registered_shows_impl_names(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "SpecificEngine", _MockExtractor())
        listed = r.list_registered()
        assert "SpecificEngine" in listed["ExtractorProtocol"]

    def test_list_registered_impl_names_are_sorted(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "Zebra", _MockExtractor())
        r.register(ExtractorProtocol, "Apple", _MockExtractor())
        names = r.list_registered()["ExtractorProtocol"]
        assert names == sorted(names)


# ---------------------------------------------------------------------------
# auto_discover — smoke test (no crash)
# ---------------------------------------------------------------------------

class TestAutoDiscover:
    def test_auto_discover_does_not_raise(self, clean_registry):
        r = get_registry()
        r.auto_discover()  # Some imports will fail; that's OK

    def test_auto_discover_sets_last_discover_timestamp(self, clean_registry):
        r = get_registry()
        assert r._last_discover is None
        r.auto_discover()
        assert r._last_discover is not None

    def test_auto_discover_populates_discovery_log(self, clean_registry):
        r = get_registry()
        r.auto_discover()
        assert isinstance(r._discovery_log, list)
        assert len(r._discovery_log) > 0

    def test_auto_discover_log_has_required_keys(self, clean_registry):
        r = get_registry()
        r.auto_discover()
        for entry in r._discovery_log:
            assert "module" in entry
            assert "class" in entry
            assert "registered" in entry

    def test_auto_discover_can_run_twice_without_crash(self, clean_registry):
        r = get_registry()
        r.auto_discover()
        r.auto_discover()


# ---------------------------------------------------------------------------
# health_check
# ---------------------------------------------------------------------------

class TestHealthCheck:
    def test_health_check_returns_dict(self, clean_registry):
        r = get_registry()
        result = r.health_check()
        assert isinstance(result, dict)

    def test_health_check_does_not_raise_with_no_registered_components(self, clean_registry):
        r = get_registry()
        r.health_check()  # must not raise

    def test_health_check_includes_registered_component(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "HealthEngine", _MockExtractor())
        result = r.health_check()
        assert "HealthEngine" in result

    def test_health_check_status_field_present(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "HealthEngine2", _MockExtractor())
        result = r.health_check()
        assert "status" in result["HealthEngine2"]

    def test_health_check_status_is_valid_value(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "StatusCheck", _MockExtractor())
        result = r.health_check()
        valid_statuses = {"healthy", "degraded", "unavailable"}
        assert result["StatusCheck"]["status"] in valid_statuses

    def test_health_check_always_returns_dict_even_after_auto_discover(self, clean_registry):
        r = get_registry()
        r.auto_discover()
        result = r.health_check()
        assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# status_summary
# ---------------------------------------------------------------------------

class TestStatusSummary:
    def test_status_summary_returns_non_empty_string(self, clean_registry):
        r = get_registry()
        summary = r.status_summary()
        assert isinstance(summary, str)
        assert len(summary) > 0

    def test_status_summary_contains_registry_header(self, clean_registry):
        r = get_registry()
        summary = r.status_summary()
        assert "SIE-X Registry" in summary

    def test_status_summary_includes_registered_component_name(self, clean_registry):
        r = get_registry()
        r.register(ExtractorProtocol, "SummaryEngine", _MockExtractor())
        summary = r.status_summary()
        assert "SummaryEngine" in summary

    def test_status_summary_runs_after_auto_discover(self, clean_registry):
        r = get_registry()
        r.auto_discover()
        summary = r.status_summary()
        assert len(summary) > 0

    def test_to_dict_is_json_serializable(self, clean_registry):
        import json
        r = get_registry()
        r.register(ExtractorProtocol, "DictEngine", _MockExtractor())
        d = r.to_dict()
        json.dumps(d)  # must not raise

    def test_to_dict_has_registered_key(self, clean_registry):
        r = get_registry()
        d = r.to_dict()
        assert "registered" in d

    def test_to_dict_has_health_key(self, clean_registry):
        r = get_registry()
        d = r.to_dict()
        assert "health" in d
