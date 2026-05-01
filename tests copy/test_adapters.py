"""
test_adapters.py — tests for sie_x.adapters

Covers: ContentWriterAdapter, WriterAdapter, AdapterOutput, AdapterRegistry.
No ML dependencies needed — uses mock_pipeline_result from conftest.
"""

import sys
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")

import json
import pytest

from sie_x.core.models import Keyword
from sie_x.core.pipeline import PipelineResult
from sie_x.adapters.base import (
    AdapterOutput,
    AdapterRegistry,
    BaseAdapter,
)
from sie_x.adapters.content_writer import ContentWriterAdapter
from sie_x.adapters.writer import WriterAdapter, GENRES


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DEFAULT_KEYWORDS = [
    Keyword(text="machine learning", score=0.92, type="CONCEPT", count=4),
    Keyword(text="OpenAI", score=0.88, type="ORG", count=2),
    Keyword(text="neural network", score=0.85, type="CONCEPT", count=3),
    Keyword(text="data pipeline", score=0.80, type="CONCEPT", count=1),
    Keyword(text="San Francisco", score=0.78, type="LOC", count=1),
    Keyword(text="transformer model", score=0.75, type="TECHNOLOGY", count=2),
    Keyword(text="Yann LeCun", score=0.72, type="PERSON", count=1),
    Keyword(text="accuracy rate", score=0.65, type="STAT", count=1),
    Keyword(text="embeddings", score=0.60, type="METHOD", count=2),
    Keyword(text="fine-tuning", score=0.55, type="METHOD", count=1),
]

_SENTINEL = object()


def _make_result(keywords=_SENTINEL, errors=None) -> PipelineResult:
    kws = _DEFAULT_KEYWORDS if keywords is _SENTINEL else keywords
    return PipelineResult(
        keywords=kws,
        metadata={"extraction": {"top_k": 10, "keywords_returned": len(kws)}},
        explanations={},
        audit_id=None,
        timings={"ExtractStep": 0.05},
        errors=errors or [],
        pipeline_name="test-pipeline",
        steps_executed=["ExtractStep"],
    )


# ---------------------------------------------------------------------------
# ContentWriterAdapter
# ---------------------------------------------------------------------------

class TestContentWriterAdapter:
    def test_get_domain_returns_content_writing(self):
        adapter = ContentWriterAdapter()
        assert adapter.get_domain() == "content-writing"

    def test_adapt_returns_adapter_output(self, mock_pipeline_result):
        adapter = ContentWriterAdapter()
        output = adapter.adapt(mock_pipeline_result)
        assert isinstance(output, AdapterOutput)

    def test_adapt_output_domain_is_content_writing(self, mock_pipeline_result):
        adapter = ContentWriterAdapter()
        output = adapter.adapt(mock_pipeline_result)
        assert output.domain == "content-writing"

    def test_adapt_constraints_has_semantic_keywords(self, mock_pipeline_result):
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        assert "semantic_keywords" in output.constraints

    def test_adapt_constraints_has_must_mention_entities(self, mock_pipeline_result):
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        assert "must_mention_entities" in output.constraints

    def test_adapt_constraints_has_tone(self, mock_pipeline_result):
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        assert "tone" in output.constraints

    def test_adapt_constraints_has_structural_hints(self, mock_pipeline_result):
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        assert "structural_hints" in output.constraints

    def test_adapt_constraints_has_length_guidance(self, mock_pipeline_result):
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        assert "length_guidance" in output.constraints

    def test_adapt_tone_is_valid_value(self, mock_pipeline_result):
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        valid_tones = {"technical", "neutral", "approachable"}
        assert output.constraints["tone"] in valid_tones

    def test_adapt_with_empty_result_adds_warning(self):
        empty_result = _make_result(keywords=[])
        output = ContentWriterAdapter().adapt(empty_result)
        assert len(output.warnings) >= 1

    def test_adapt_with_errors_in_result_reports_warnings(self):
        result = _make_result(errors=["Something went wrong"])
        output = ContentWriterAdapter().adapt(result)
        assert any("error" in w.lower() or "pipeline" in w.lower() for w in output.warnings)

    def test_get_smart_constraints_returns_dict(self, mock_pipeline_result):
        adapter = ContentWriterAdapter()
        constraints = adapter.get_smart_constraints(mock_pipeline_result)
        assert isinstance(constraints, dict)

    def test_repr_contains_domain(self):
        adapter = ContentWriterAdapter()
        assert "content-writing" in repr(adapter)


# ---------------------------------------------------------------------------
# WriterAdapter
# ---------------------------------------------------------------------------

class TestWriterAdapter:
    def test_guest_post_get_domain(self):
        adapter = WriterAdapter("guest-post")
        assert adapter.get_domain() == "writer-guest-post"

    def test_long_form_essay_get_domain(self):
        adapter = WriterAdapter("long-form-essay")
        assert adapter.get_domain() == "writer-long-form-essay"

    def test_product_announcement_get_domain(self):
        adapter = WriterAdapter("product-announcement")
        assert adapter.get_domain() == "writer-product-announcement"

    def test_general_get_domain(self):
        adapter = WriterAdapter("general")
        assert adapter.get_domain() == "writer-general"

    def test_adapt_returns_adapter_output(self, mock_pipeline_result):
        adapter = WriterAdapter("guest-post")
        output = adapter.adapt(mock_pipeline_result)
        assert isinstance(output, AdapterOutput)

    def test_adapt_output_has_genre_conventions(self, mock_pipeline_result):
        output = WriterAdapter("guest-post").adapt(mock_pipeline_result)
        assert "genre_conventions" in output.constraints

    def test_adapt_output_has_anti_detection_rules(self, mock_pipeline_result):
        output = WriterAdapter("guest-post").adapt(mock_pipeline_result)
        assert "anti_detection_rules" in output.constraints

    def test_anti_detection_rules_has_at_least_5_entries(self, mock_pipeline_result):
        for genre in GENRES:
            output = WriterAdapter(genre).adapt(mock_pipeline_result)
            rules = output.constraints["anti_detection_rules"]
            assert len(rules) >= 5, f"Genre {genre!r} has only {len(rules)} anti_detection_rules"

    def test_adapt_output_has_source_grounding(self, mock_pipeline_result):
        output = WriterAdapter("guest-post").adapt(mock_pipeline_result)
        assert "source_grounding" in output.constraints

    def test_source_grounding_has_must_cite_key(self, mock_pipeline_result):
        sg = WriterAdapter("guest-post").adapt(mock_pipeline_result).constraints["source_grounding"]
        assert "must_cite" in sg

    def test_source_grounding_has_verify_before_publish_key(self, mock_pipeline_result):
        sg = WriterAdapter("guest-post").adapt(mock_pipeline_result).constraints["source_grounding"]
        assert "verify_before_publish" in sg

    def test_different_genres_produce_different_genre_conventions(self, mock_pipeline_result):
        gp = WriterAdapter("guest-post").adapt(mock_pipeline_result).constraints["genre_conventions"]
        lfe = WriterAdapter("long-form-essay").adapt(mock_pipeline_result).constraints["genre_conventions"]
        pa = WriterAdapter("product-announcement").adapt(mock_pipeline_result).constraints["genre_conventions"]
        # Each genre must produce distinct conventions
        assert gp != lfe
        assert lfe != pa
        assert gp != pa

    def test_adapt_all_genres_without_crash(self, mock_pipeline_result):
        for genre in GENRES:
            output = WriterAdapter(genre).adapt(mock_pipeline_result)
            assert isinstance(output, AdapterOutput)

    def test_structural_scaffolding_key_present(self, mock_pipeline_result):
        output = WriterAdapter("guest-post").adapt(mock_pipeline_result)
        assert "structural_scaffolding" in output.constraints

    def test_guest_post_genre_conventions_has_hook_structure(self, mock_pipeline_result):
        gc = WriterAdapter("guest-post").adapt(mock_pipeline_result).constraints["genre_conventions"]
        assert "hook_structure" in gc

    def test_long_form_essay_genre_conventions_has_thesis_construction(self, mock_pipeline_result):
        gc = WriterAdapter("long-form-essay").adapt(mock_pipeline_result).constraints["genre_conventions"]
        assert "thesis_construction" in gc

    def test_product_announcement_conventions_has_problem_framing(self, mock_pipeline_result):
        gc = WriterAdapter("product-announcement").adapt(mock_pipeline_result).constraints["genre_conventions"]
        assert "problem_framing" in gc


# ---------------------------------------------------------------------------
# AdapterOutput
# ---------------------------------------------------------------------------

class TestAdapterOutput:
    def _make_output(self) -> AdapterOutput:
        return AdapterOutput(
            domain="test-domain",
            constraints={
                "keywords": ["alpha", "beta", "gamma"],
                "tone": "neutral",
                "nested": {"key": "value"},
            },
            prompt_variables={"TITLE": "My Article", "TONE": "neutral"},
            metadata={"adapter_version": "1.0"},
            warnings=["test warning"],
        )

    def test_to_dict_returns_dict(self):
        d = self._make_output().to_dict()
        assert isinstance(d, dict)

    def test_to_dict_has_expected_keys(self):
        d = self._make_output().to_dict()
        for key in ("domain", "constraints", "prompt_variables", "metadata", "warnings"):
            assert key in d

    def test_to_dict_is_json_serializable(self):
        d = self._make_output().to_dict()
        json.dumps(d)  # must not raise

    def test_to_prompt_context_returns_non_empty_string(self):
        ctx = self._make_output().to_prompt_context()
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_to_prompt_context_contains_domain(self):
        ctx = self._make_output().to_prompt_context()
        assert "test-domain" in ctx

    def test_to_prompt_context_contains_warning(self):
        ctx = self._make_output().to_prompt_context()
        assert "test warning" in ctx

    def test_to_prompt_context_contains_constraints_keys(self):
        ctx = self._make_output().to_prompt_context()
        assert "keywords" in ctx
        assert "tone" in ctx

    def test_to_prompt_context_no_warnings_shows_none(self):
        output = AdapterOutput(domain="d", warnings=[])
        ctx = output.to_prompt_context()
        assert "Warnings: none" in ctx

    def test_repr_contains_domain(self):
        output = AdapterOutput(domain="my-domain")
        assert "my-domain" in repr(output)

    def test_real_adapter_output_is_json_serializable(self, mock_pipeline_result):
        """End-to-end: ContentWriterAdapter output must survive json.dumps."""
        output = ContentWriterAdapter().adapt(mock_pipeline_result)
        json.dumps(output.to_dict())

    def test_writer_adapter_output_is_json_serializable(self, mock_pipeline_result):
        """End-to-end: WriterAdapter output must survive json.dumps."""
        output = WriterAdapter("guest-post").adapt(mock_pipeline_result)
        json.dumps(output.to_dict())


# ---------------------------------------------------------------------------
# AdapterRegistry
# ---------------------------------------------------------------------------

class TestAdapterRegistry:
    def setup_method(self):
        """Preserve original state and restore it after the test."""
        self._original = dict(AdapterRegistry._adapters)

    def teardown_method(self):
        AdapterRegistry._adapters.clear()
        AdapterRegistry._adapters.update(self._original)

    def test_list_domains_includes_content_writing(self):
        """content-writing is registered at import time in adapters/__init__.py."""
        import sie_x.adapters  # trigger auto-registration
        domains = AdapterRegistry.list_domains()
        assert "content-writing" in domains

    def test_list_domains_returns_sorted_list(self):
        domains = AdapterRegistry.list_domains()
        assert domains == sorted(domains)

    def test_register_and_get_round_trip(self):
        class _TestAdapter(ContentWriterAdapter):
            def get_domain(self):
                return "test-registry-domain"
        AdapterRegistry.register("test-registry-domain", _TestAdapter)
        cls = AdapterRegistry.get("test-registry-domain")
        assert cls is _TestAdapter

    def test_get_unknown_domain_returns_none(self):
        result = AdapterRegistry.get("non-existent-domain-xyz")
        assert result is None

    def test_get_returns_class_not_instance(self):
        import sie_x.adapters
        cls = AdapterRegistry.get("content-writing")
        assert cls is ContentWriterAdapter

    def test_instantiate_from_registry(self):
        import sie_x.adapters
        cls = AdapterRegistry.get("content-writing")
        instance = cls()
        assert isinstance(instance, ContentWriterAdapter)

    def test_clear_removes_all(self):
        AdapterRegistry.clear()
        assert AdapterRegistry.list_domains() == []

    def test_writer_genres_registered_after_import(self):
        import sie_x.adapters.writer  # triggers genre registration
        domains = AdapterRegistry.list_domains()
        # At least one writer-genre domain must be present
        writer_domains = [d for d in domains if d.startswith("writer-")]
        assert len(writer_domains) > 0
