"""
test_contracts.py — tests for sie_x.core.contracts

Covers: runtime_checkable, check_compliance (compliant / non-compliant),
        register_implementation / get_implementations round-trip,
        validate_existing (smoke test — no crash, returns dict).
"""

import sys
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")

import pytest

from sie_x.core.contracts import (
    ExtractorProtocol,
    TransformerProtocol,
    CacheProtocol,
    AsyncCacheProtocol,
    AuditProtocol,
    MetricSinkProtocol,
    ExplainerProtocol,
    ExportProtocol,
    PipelineStepProtocol,
    AdapterProtocol,
    check_compliance,
    register_implementation,
    get_implementations,
    validate_existing,
    _IMPLEMENTATIONS,
)
from typing import Protocol, runtime_checkable


# ---------------------------------------------------------------------------
# Helpers — minimal compliant and non-compliant classes per protocol
# ---------------------------------------------------------------------------

class _GoodExtractor:
    def extract(self, text: str, top_k: int = 10) -> list:
        return []
    async def extract_async(self, text: str, top_k: int = 10) -> list:
        return []

class _BadExtractor:
    """Missing both extract and extract_async."""
    pass

class _GoodTransformer:
    def inject(self, engine) -> "TransformerProtocol":
        return self
    def transform_extraction(self, keywords: list) -> list:
        return keywords
    def get_domain(self) -> str:
        return "test"

class _BadTransformer:
    pass

class _GoodCache:
    def get(self, key: str):
        return None
    def set(self, key: str, value, ttl=None) -> None:
        pass
    def delete(self, key: str) -> None:
        pass
    def clear(self) -> None:
        pass

class _BadCache:
    """Only has get; missing set, delete, clear."""
    def get(self, key: str):
        return None

class _GoodExporter:
    def to_json(self, keywords: list, metadata=None) -> str:
        return "{}"
    def to_csv(self, keywords: list) -> str:
        return ""

class _BadExporter:
    pass

class _GoodPipelineStep:
    name: str = "test-step"
    async def execute(self, context) -> object:
        return context
    def validate(self) -> bool:
        return True

class _BadPipelineStep:
    pass

class _GoodAdapter:
    def get_domain(self) -> str:
        return "test-domain"
    def adapt(self, result, context: dict) -> object:
        return {}
    def get_smart_constraints(self, result, **kwargs) -> dict:
        return {}

class _BadAdapter:
    pass


# ---------------------------------------------------------------------------
# runtime_checkable
# ---------------------------------------------------------------------------

class TestRuntimeCheckable:
    def test_extractor_protocol_is_runtime_checkable(self):
        """isinstance() must not raise TypeError for @runtime_checkable protocols."""
        instance = _GoodExtractor()
        # This should not raise — result is True or False, not an error
        result = isinstance(instance, ExtractorProtocol)
        assert isinstance(result, bool)

    def test_transformer_protocol_is_runtime_checkable(self):
        assert isinstance(isinstance(_GoodTransformer(), TransformerProtocol), bool)

    def test_cache_protocol_is_runtime_checkable(self):
        assert isinstance(isinstance(_GoodCache(), CacheProtocol), bool)

    def test_export_protocol_is_runtime_checkable(self):
        assert isinstance(isinstance(_GoodExporter(), ExportProtocol), bool)

    def test_pipeline_step_protocol_is_runtime_checkable(self):
        assert isinstance(isinstance(_GoodPipelineStep(), PipelineStepProtocol), bool)

    def test_adapter_protocol_is_runtime_checkable(self):
        assert isinstance(isinstance(_GoodAdapter(), AdapterProtocol), bool)

    def test_metric_sink_protocol_is_runtime_checkable(self):
        class _M:
            def increment(self, name, value=1.0, labels=None): pass
            def observe(self, name, value, labels=None): pass
            def gauge(self, name, value, labels=None): pass
        assert isinstance(isinstance(_M(), MetricSinkProtocol), bool)


# ---------------------------------------------------------------------------
# check_compliance — compliant objects
# ---------------------------------------------------------------------------

class TestCheckComplianceCompliant:
    def test_good_extractor_is_compliant(self):
        compliant, missing = check_compliance(_GoodExtractor, ExtractorProtocol)
        assert compliant is True
        assert missing == []

    def test_good_transformer_is_compliant(self):
        compliant, missing = check_compliance(_GoodTransformer, TransformerProtocol)
        assert compliant is True
        assert missing == []

    def test_good_cache_is_compliant(self):
        compliant, missing = check_compliance(_GoodCache, CacheProtocol)
        assert compliant is True
        assert missing == []

    def test_good_exporter_is_compliant(self):
        compliant, missing = check_compliance(_GoodExporter, ExportProtocol)
        assert compliant is True
        assert missing == []

    def test_good_adapter_is_compliant(self):
        compliant, missing = check_compliance(_GoodAdapter, AdapterProtocol)
        assert compliant is True
        assert missing == []

    def test_good_pipeline_step_is_compliant(self):
        compliant, missing = check_compliance(_GoodPipelineStep, PipelineStepProtocol)
        assert compliant is True
        assert missing == []


# ---------------------------------------------------------------------------
# check_compliance — non-compliant objects
# ---------------------------------------------------------------------------

class TestCheckComplianceNonCompliant:
    def test_bad_extractor_returns_false(self):
        compliant, missing = check_compliance(_BadExtractor, ExtractorProtocol)
        assert compliant is False
        assert len(missing) > 0

    def test_bad_extractor_missing_methods_listed(self):
        _, missing = check_compliance(_BadExtractor, ExtractorProtocol)
        # Should list extract and/or extract_async
        assert any("extract" in m for m in missing)

    def test_bad_transformer_returns_false(self):
        compliant, missing = check_compliance(_BadTransformer, TransformerProtocol)
        assert compliant is False

    def test_bad_cache_missing_methods_reported(self):
        compliant, missing = check_compliance(_BadCache, CacheProtocol)
        assert compliant is False
        # Missing set, delete, clear
        assert len(missing) >= 1

    def test_bad_exporter_returns_false(self):
        compliant, _ = check_compliance(_BadExporter, ExportProtocol)
        assert compliant is False

    def test_bad_adapter_returns_false(self):
        compliant, _ = check_compliance(_BadAdapter, AdapterProtocol)
        assert compliant is False

    def test_plain_object_is_not_compliant_with_extractor_protocol(self):
        compliant, _ = check_compliance(object(), ExtractorProtocol)
        assert compliant is False


# ---------------------------------------------------------------------------
# register_implementation / get_implementations round-trip
# ---------------------------------------------------------------------------

class TestRegistrationRoundTrip:
    def setup_method(self):
        """Clear any existing registrations for the test protocol."""
        _IMPLEMENTATIONS.pop(_DummyProtocol, None)

    def test_register_and_get_round_trip(self):
        register_implementation(_DummyProtocol, _GoodExtractor, "GoodExtractor")
        impls = get_implementations(_DummyProtocol)
        names = [name for name, _ in impls]
        assert "GoodExtractor" in names

    def test_get_implementations_returns_empty_for_unknown_protocol(self):
        @runtime_checkable
        class _NeverRegistered(Protocol):
            def do_thing(self) -> None: ...

        impls = get_implementations(_NeverRegistered)
        assert impls == []

    def test_register_multiple_implementations(self):
        register_implementation(_DummyProtocol, _GoodExtractor, "Impl1")
        register_implementation(_DummyProtocol, _GoodExtractor, "Impl2")
        impls = get_implementations(_DummyProtocol)
        names = [n for n, _ in impls]
        assert "Impl1" in names
        assert "Impl2" in names

    def test_register_uses_class_name_when_no_name_given(self):
        register_implementation(_DummyProtocol, _GoodExtractor)
        impls = get_implementations(_DummyProtocol)
        names = [n for n, _ in impls]
        assert "_GoodExtractor" in names

    def test_get_implementations_returns_list_of_tuples(self):
        register_implementation(_DummyProtocol, _GoodExtractor, "Tuple")
        impls = get_implementations(_DummyProtocol)
        assert isinstance(impls, list)
        assert all(isinstance(item, tuple) and len(item) == 2 for item in impls)


# Dummy protocol used only by the round-trip tests
@runtime_checkable
class _DummyProtocol(Protocol):
    def dummy_method(self) -> None: ...


# ---------------------------------------------------------------------------
# validate_existing — smoke test (no crash, returns dict)
# ---------------------------------------------------------------------------

class TestValidateExisting:
    def test_validate_existing_returns_dict(self):
        result = validate_existing()
        assert isinstance(result, dict)

    def test_validate_existing_non_empty(self):
        result = validate_existing()
        assert len(result) > 0

    def test_validate_existing_values_are_tuples(self):
        result = validate_existing()
        for key, value in result.items():
            assert isinstance(value, tuple), f"Key {key!r} did not return a tuple"
            assert len(value) == 2

    def test_validate_existing_tuple_contains_bool_and_list(self):
        result = validate_existing()
        for key, (compliant, missing) in result.items():
            assert isinstance(compliant, bool), f"{key}: first element must be bool"
            assert isinstance(missing, list), f"{key}: second element must be list"

    def test_validate_existing_keys_are_strings(self):
        result = validate_existing()
        for key in result:
            assert isinstance(key, str)

    def test_validate_existing_does_not_raise_on_missing_optional_deps(self):
        """validate_existing is supposed to handle ImportError gracefully."""
        # If we reach here without exception, the test passes
        validate_existing()
