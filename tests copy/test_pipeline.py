"""
test_pipeline.py — tests for sie_x.core.pipeline

Covers: PipelineContext, Pipeline CRUD, run_sync, describe, validate_all,
        error resilience, empty pipeline, ExportStep, custom step.
"""

import sys
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")

import pytest

from sie_x.core.models import Keyword
from sie_x.core.pipeline import (
    Pipeline,
    PipelineContext,
    PipelineResult,
    PipelineStep,
    ExtractStep,
    ExportStep,
)


# ---------------------------------------------------------------------------
# Helpers / minimal concrete steps
# ---------------------------------------------------------------------------

class _FakeStep(PipelineStep):
    """Step that appends a marker to context.metadata['executed']."""

    def __init__(self, name: str, should_fail: bool = False, valid: bool = True):
        super().__init__(name=name)
        self._should_fail = should_fail
        self._valid = valid

    def validate(self) -> bool:
        return self._valid

    async def execute(self, context: PipelineContext) -> PipelineContext:
        if self._should_fail:
            raise RuntimeError(f"Step {self._name} intentionally failed")
        executed = context.metadata.setdefault("executed", [])
        executed.append(self._name)
        return context


class _MockEngine:
    def extract(self, text: str, top_k: int = 10):
        return [
            Keyword(text="alpha", score=0.9, type="CONCEPT"),
            Keyword(text="beta", score=0.8, type="CONCEPT"),
        ][:top_k]


# ---------------------------------------------------------------------------
# PipelineContext
# ---------------------------------------------------------------------------

class TestPipelineContext:
    def test_creation_with_required_fields(self):
        ctx = PipelineContext(text="hello world")
        assert ctx.text == "hello world"
        assert ctx.language == "en"
        assert ctx.keywords == []
        assert ctx.errors == []
        assert ctx.metadata == {}
        assert ctx.timings == {}

    def test_custom_language(self):
        ctx = PipelineContext(text="bonjour", language="fr")
        assert ctx.language == "fr"

    def test_metadata_is_mutable(self):
        ctx = PipelineContext(text="x")
        ctx.metadata["key"] = "value"
        assert ctx.metadata["key"] == "value"

    def test_errors_accumulate(self):
        ctx = PipelineContext(text="x")
        ctx.errors.append("err1")
        ctx.errors.append("err2")
        assert len(ctx.errors) == 2

    def test_keywords_field(self):
        kw = Keyword(text="test", score=0.5, type="CONCEPT")
        ctx = PipelineContext(text="x", keywords=[kw])
        assert len(ctx.keywords) == 1
        assert ctx.keywords[0].text == "test"

    def test_explanations_default_empty(self):
        ctx = PipelineContext(text="x")
        assert ctx.explanations == {}

    def test_audit_id_default_none(self):
        ctx = PipelineContext(text="x")
        assert ctx.audit_id is None


# ---------------------------------------------------------------------------
# Pipeline — construction and step management
# ---------------------------------------------------------------------------

class TestPipelineStepManagement:
    def test_empty_pipeline_has_zero_steps(self):
        p = Pipeline("test")
        assert len(p) == 0

    def test_add_step_returns_self_for_chaining(self):
        p = Pipeline("test")
        step = _FakeStep("s1")
        result = p.add_step(step)
        assert result is p

    def test_add_multiple_steps(self):
        p = (
            Pipeline("test")
            .add_step(_FakeStep("s1"))
            .add_step(_FakeStep("s2"))
            .add_step(_FakeStep("s3"))
        )
        assert len(p) == 3

    def test_remove_step_by_name(self):
        p = (
            Pipeline("test")
            .add_step(_FakeStep("s1"))
            .add_step(_FakeStep("s2"))
        )
        p.remove_step("s1")
        assert len(p) == 1

    def test_remove_step_returns_self(self):
        p = Pipeline("test").add_step(_FakeStep("s1"))
        result = p.remove_step("s1")
        assert result is p

    def test_remove_nonexistent_step_is_noop(self):
        p = Pipeline("test").add_step(_FakeStep("s1"))
        p.remove_step("doesnt-exist")
        assert len(p) == 1

    def test_remove_all_steps_with_matching_name(self):
        """remove_step() removes ALL steps with the given name (list comprehension behaviour)."""
        p = (
            Pipeline("test")
            .add_step(_FakeStep("s1"))
            .add_step(_FakeStep("s1"))
            .add_step(_FakeStep("s2"))
        )
        p.remove_step("s1")
        # Both s1 steps are removed; s2 remains
        assert len(p) == 1
        assert p._steps[0].name == "s2"

    def test_repr_contains_name_and_step_count(self):
        p = Pipeline("my-pipe").add_step(_FakeStep("s1"))
        r = repr(p)
        assert "my-pipe" in r
        assert "1" in r


# ---------------------------------------------------------------------------
# Pipeline.validate_all
# ---------------------------------------------------------------------------

class TestValidateAll:
    def test_all_valid_steps_returns_empty_list(self):
        p = Pipeline("test").add_step(_FakeStep("s1")).add_step(_FakeStep("s2"))
        issues = p.validate_all()
        assert issues == []

    def test_invalid_step_reported(self):
        p = Pipeline("test").add_step(_FakeStep("broken", valid=False))
        issues = p.validate_all()
        assert len(issues) >= 1
        assert any("broken" in i for i in issues)

    def test_mixed_valid_invalid(self):
        p = (
            Pipeline("test")
            .add_step(_FakeStep("ok"))
            .add_step(_FakeStep("bad", valid=False))
        )
        issues = p.validate_all()
        assert len(issues) == 1

    def test_empty_pipeline_validate_all_returns_empty(self):
        issues = Pipeline("empty").validate_all()
        assert issues == []


# ---------------------------------------------------------------------------
# Pipeline.describe
# ---------------------------------------------------------------------------

class TestDescribe:
    def test_describe_contains_pipeline_name(self):
        desc = Pipeline("my-pipeline").describe()
        assert "my-pipeline" in desc

    def test_describe_shows_step_count(self):
        p = Pipeline("p").add_step(_FakeStep("s1")).add_step(_FakeStep("s2"))
        desc = p.describe()
        assert "2" in desc

    def test_describe_shows_step_names(self):
        p = Pipeline("p").add_step(_FakeStep("extraction-step"))
        desc = p.describe()
        assert "extraction-step" in desc

    def test_describe_shows_ok_for_valid_step(self):
        p = Pipeline("p").add_step(_FakeStep("s1", valid=True))
        desc = p.describe()
        assert "OK" in desc

    def test_describe_shows_invalid_for_bad_step(self):
        p = Pipeline("p").add_step(_FakeStep("s1", valid=False))
        desc = p.describe()
        assert "INVALID" in desc

    def test_empty_pipeline_describe_runs_without_crash(self):
        desc = Pipeline("empty").describe()
        assert "0 steps" in desc


# ---------------------------------------------------------------------------
# Pipeline.run_sync with ExtractStep + ExportStep
# ---------------------------------------------------------------------------

class TestRunSync:
    def test_run_sync_returns_pipeline_result(self):
        engine = _MockEngine()
        result = (
            Pipeline("test")
            .add_step(ExtractStep(engine))
            .run_sync("some article text")
        )
        assert isinstance(result, PipelineResult)

    def test_run_sync_populates_keywords(self):
        engine = _MockEngine()
        result = Pipeline("test").add_step(ExtractStep(engine)).run_sync("text")
        assert len(result.keywords) > 0
        assert all(hasattr(kw, "text") for kw in result.keywords)

    def test_run_sync_records_steps_executed(self):
        engine = _MockEngine()
        result = (
            Pipeline("test")
            .add_step(ExtractStep(engine, name="MyExtract"))
            .run_sync("text")
        )
        assert "MyExtract" in result.steps_executed

    def test_run_sync_with_export_step_adds_export_to_metadata(self):
        engine = _MockEngine()
        result = (
            Pipeline("test")
            .add_step(ExtractStep(engine))
            .add_step(ExportStep())
            .run_sync("text")
        )
        assert "export" in result.metadata
        assert "keywords" in result.metadata["export"]

    def test_run_sync_records_timings(self):
        engine = _MockEngine()
        result = Pipeline("test").add_step(ExtractStep(engine)).run_sync("text")
        assert len(result.timings) > 0
        assert all(v >= 0 for v in result.timings.values())

    def test_run_sync_pipeline_name_preserved(self):
        result = Pipeline("named-pipeline").run_sync("text")
        assert result.pipeline_name == "named-pipeline"

    def test_run_sync_passes_language_through(self):
        """language in run_sync does not crash and is accepted."""
        engine = _MockEngine()
        result = (
            Pipeline("test")
            .add_step(ExtractStep(engine))
            .run_sync("du texte", language="fr")
        )
        assert isinstance(result, PipelineResult)

    def test_run_sync_kwargs_merge_into_metadata(self):
        """Extra kwargs passed to run_sync are visible in result.metadata."""
        result = Pipeline("test").run_sync("x", custom_key="custom_val")
        assert result.metadata.get("custom_key") == "custom_val"


# ---------------------------------------------------------------------------
# Error resilience
# ---------------------------------------------------------------------------

class TestErrorResilience:
    def test_failing_step_does_not_crash_pipeline(self):
        p = (
            Pipeline("test")
            .add_step(_FakeStep("good"))
            .add_step(_FakeStep("failing", should_fail=True))
            .add_step(_FakeStep("also-good"))
        )
        result = p.run_sync("text")
        # Pipeline must complete and return a result
        assert isinstance(result, PipelineResult)

    def test_failing_step_error_captured_in_errors(self):
        p = Pipeline("test").add_step(_FakeStep("bomb", should_fail=True))
        result = p.run_sync("text")
        assert len(result.errors) >= 1
        assert any("bomb" in e for e in result.errors)

    def test_steps_after_failure_still_execute(self):
        p = (
            Pipeline("test")
            .add_step(_FakeStep("bomb", should_fail=True))
            .add_step(_FakeStep("survivor"))
        )
        result = p.run_sync("text")
        assert "survivor" in result.steps_executed

    def test_invalid_step_skipped_not_crashed(self):
        """A step with validate()=False should be skipped, not crash the run."""
        p = (
            Pipeline("test")
            .add_step(_FakeStep("valid-step"))
            .add_step(_FakeStep("skip-me", valid=False))
        )
        result = p.run_sync("text")
        assert "skip-me" not in result.steps_executed
        # The skip is recorded as an error note
        assert any("skip-me" in e for e in result.errors)


# ---------------------------------------------------------------------------
# Empty pipeline
# ---------------------------------------------------------------------------

class TestEmptyPipeline:
    def test_empty_pipeline_run_returns_result(self):
        result = Pipeline("empty").run_sync("any text")
        assert isinstance(result, PipelineResult)

    def test_empty_pipeline_no_keywords(self):
        result = Pipeline("empty").run_sync("any text")
        assert result.keywords == []

    def test_empty_pipeline_no_steps_executed(self):
        result = Pipeline("empty").run_sync("any text")
        assert result.steps_executed == []

    def test_empty_pipeline_no_errors(self):
        result = Pipeline("empty").run_sync("any text")
        assert result.errors == []


# ---------------------------------------------------------------------------
# PipelineResult serialisation
# ---------------------------------------------------------------------------

class TestPipelineResultSerialization:
    def test_to_dict_is_json_serializable(self):
        import json
        engine = _MockEngine()
        result = Pipeline("test").add_step(ExtractStep(engine)).run_sync("text")
        d = result.to_dict()
        # Should not raise
        json.dumps(d)

    def test_to_dict_has_expected_keys(self):
        result = Pipeline("test").run_sync("x")
        d = result.to_dict()
        for key in ("pipeline_name", "steps_executed", "keywords", "errors", "timings"):
            assert key in d
