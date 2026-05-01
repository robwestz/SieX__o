"""
SIE-X End-to-End Proof Script
Runs without any ML dependencies — mocks everything heavy.
Exit 0 on success, 1 on any failure.
"""

import sys
import traceback

# Ensure sie_x is importable as a package
sys.path.insert(0, "D:/")

SAMPLE_TEXT = (
    "Machine learning is transforming the healthcare industry. "
    "Companies like OpenAI and DeepMind are building AI tools that help "
    "doctors diagnose diseases faster. A recent study showed that deep "
    "learning models can detect cancer with 94% accuracy. The field of "
    "natural language processing enables automated medical record analysis."
)

passed = []
failed = []


def step(label):
    print(f"\n{'='*60}")
    print(f"STEP: {label}")
    print("=" * 60)


def ok(msg):
    print(f"  OK  {msg}")
    passed.append(msg)


def fail(msg, exc=None):
    print(f"  FAIL {msg}")
    if exc:
        traceback.print_exc()
    failed.append(msg)


# ---------------------------------------------------------------------------
# Step 1: Mock engine
# ---------------------------------------------------------------------------
step("1 — Create mock engine (no spacy/sentence-transformers needed)")
try:
    from sie_x.core.models import Keyword

    class MockEngine:
        """Returns deterministic fake keywords for testing."""

        def extract(self, text: str, top_k: int = 10, **kwargs):
            fake = [
                Keyword(
                    text="machine learning", score=0.92, type="TECHNOLOGY", count=2, confidence=0.95
                ),
                Keyword(
                    text="healthcare industry", score=0.88, type="FIELD", count=1, confidence=0.90
                ),
                Keyword(
                    text="deep learning", score=0.85, type="TECHNOLOGY", count=1, confidence=0.88
                ),
                Keyword(
                    text="natural language processing",
                    score=0.82,
                    type="TECHNOLOGY",
                    count=1,
                    confidence=0.86,
                ),
                Keyword(text="OpenAI", score=0.80, type="ORG", count=1, confidence=0.97),
                Keyword(text="DeepMind", score=0.78, type="ORG", count=1, confidence=0.95),
                Keyword(
                    text="cancer detection", score=0.75, type="CONCEPT", count=1, confidence=0.85
                ),
                Keyword(text="doctors", score=0.70, type="PERSON", count=1, confidence=0.82),
                Keyword(text="AI tools", score=0.68, type="TOOL", count=1, confidence=0.80),
                Keyword(text="94% accuracy", score=0.65, type="STAT", count=1, confidence=0.78),
            ]
            return fake[:top_k]

    mock_engine = MockEngine()
    test_kws = mock_engine.extract("test", top_k=3)
    ok(f"MockEngine created — sample extract returns {len(test_kws)} keywords")
except Exception as e:
    fail("MockEngine creation failed", e)


# ---------------------------------------------------------------------------
# Step 2: Build pipeline
# ---------------------------------------------------------------------------
step("2 — Build Pipeline: ExtractStep(mock_engine) → ExportStep")
try:
    from sie_x.core.pipeline import ExportStep, ExtractStep, Pipeline

    pipeline = (
        Pipeline("e2e-proof").add_step(ExtractStep(mock_engine, top_k=10)).add_step(ExportStep())
    )
    ok(f"Pipeline built: {pipeline}")
    issues = pipeline.validate_all()
    if issues:
        fail(f"Pipeline validation issues: {issues}")
    else:
        ok("Pipeline validation: all steps valid")
except Exception as e:
    fail("Pipeline construction failed", e)


# ---------------------------------------------------------------------------
# Step 3: Run pipeline
# ---------------------------------------------------------------------------
step("3 — Run pipeline on sample text")
pipeline_result = None
try:
    pipeline_result = pipeline.run_sync(SAMPLE_TEXT)
    ok(
        f"Pipeline ran — keywords: {len(pipeline_result.keywords)}, "
        f"steps: {pipeline_result.steps_executed}, "
        f"errors: {pipeline_result.errors}"
    )
    if len(pipeline_result.keywords) == 0:
        fail("Pipeline returned zero keywords")
    else:
        ok(
            f"Top keyword: '{pipeline_result.keywords[0].text}' "
            f"(score={pipeline_result.keywords[0].score})"
        )
except Exception as e:
    fail("Pipeline run failed", e)


# ---------------------------------------------------------------------------
# Step 4: Pass to ContentWriterAdapter
# ---------------------------------------------------------------------------
step("4 — Pass PipelineResult to ContentWriterAdapter")
adapter = None
adapter_output = None
try:
    from sie_x.adapters.content_writer import ContentWriterAdapter

    adapter = ContentWriterAdapter(top_k=8)
    adapter_output = adapter.adapt(pipeline_result)
    ok(f"Adapter produced output: {adapter_output}")
except Exception as e:
    fail("ContentWriterAdapter.adapt() failed", e)


# ---------------------------------------------------------------------------
# Step 5: Inspect smart_constraints
# ---------------------------------------------------------------------------
step("5 — Inspect AdapterOutput.smart_constraints (via get_smart_constraints)")
try:
    smart = adapter.get_smart_constraints(pipeline_result)
    keys = list(smart.keys())
    ok(f"smart_constraints keys: {keys}")
    ok(f"  tone = {smart.get('tone')}")
    ok(f"  length_guidance = {smart.get('length_guidance')}")
    ok(f"  semantic_keywords count = {len(smart.get('semantic_keywords', []))}")
    ok(f"  must_mention_entities count = {len(smart.get('must_mention_entities', []))}")
    ok(f"  structural_hints count = {len(smart.get('structural_hints', []))}")
except Exception as e:
    fail("smart_constraints inspection failed", e)


# ---------------------------------------------------------------------------
# Step 6: Render prompt template
# ---------------------------------------------------------------------------
step("6 — Render prompt template via adapter.render_prompt()")
rendered_prompt = None
try:
    rendered_prompt = adapter.render_prompt(adapter_output)
    if rendered_prompt is None:
        fail("render_prompt() returned None — template not found")
    else:
        ok(f"Prompt rendered — total length: {len(rendered_prompt)} chars")
except Exception as e:
    fail("render_prompt() failed", e)


# ---------------------------------------------------------------------------
# Step 7: Print summary
# ---------------------------------------------------------------------------
step("7 — Summary output")
print("\n--- Pipeline Result Summary ---")
print(f"  Pipeline name  : {pipeline_result.pipeline_name}")
print(f"  Steps executed : {pipeline_result.steps_executed}")
print(f"  Keywords found : {len(pipeline_result.keywords)}")
print(f"  Errors         : {pipeline_result.errors or 'none'}")

print("\n--- Adapter Constraints ---")
if adapter_output:
    print(f"  Domain         : {adapter_output.domain}")
    print(f"  Tone           : {adapter_output.constraints.get('tone')}")
    print(
        f"  Semantic kws   : {[k['text'] for k in adapter_output.constraints.get('semantic_keywords', [])]}"
    )
    print(
        f"  Must mention   : {[e['text'] for e in adapter_output.constraints.get('must_mention_entities', [])]}"
    )
    print(
        f"  Length target  : {adapter_output.constraints.get('length_guidance', {}).get('target')} words"
    )
    print(f"  Warnings       : {adapter_output.warnings or 'none'}")

print("\n--- Rendered Prompt Excerpt (first 500 chars) ---")
if rendered_prompt:
    print(rendered_prompt[:500])
else:
    print("  (no rendered prompt)")


# ---------------------------------------------------------------------------
# Step 8: Health validators
# ---------------------------------------------------------------------------
step("8 — Run health validators")
health_results = None
try:
    from sie_x.health.validators import run_all

    health_results = run_all()
    for name, result in health_results.items():
        status = "PASS" if result.get("passed") else "FAIL"
        detail = result.get("reason") or "OK"
        print(f"  [{status}] {name}: {detail}")
        if result.get("passed"):
            ok(f"health/{name} passed")
        else:
            fail(f"health/{name} failed: {detail}")
except Exception as e:
    fail("Health validators failed", e)


# ---------------------------------------------------------------------------
# Step 9: Registry via auto_discover()
# ---------------------------------------------------------------------------
step("9 — Registry status via auto_discover()")
try:
    from sie_x.core.registry import get_registry

    registry = get_registry()
    registry.auto_discover()
    summary = registry.status_summary()
    print(summary)
    ok("Registry auto_discover() succeeded")
except Exception as e:
    fail("Registry auto_discover() failed", e)


# ---------------------------------------------------------------------------
# Step 10: Config via get_config()
# ---------------------------------------------------------------------------
step("10 — Config via get_config()")
try:
    from sie_x.core.config import get_config

    cfg = get_config()
    print(f"  engine_mode    = {cfg.engine_mode}")
    print(f"  default_top_k  = {cfg.default_top_k}")
    print(f"  api_port       = {cfg.api_port}")
    print(f"  cache_backend  = {cfg.cache_backend}")
    ok(f"get_config() returned SIEXConfig (engine_mode={cfg.engine_mode})")
except Exception as e:
    fail("get_config() failed", e)


# ---------------------------------------------------------------------------
# Final verdict
# ---------------------------------------------------------------------------
print(f"\n{'='*60}")
print("FINAL VERDICT")
print("=" * 60)
print(f"  Passed: {len(passed)}")
print(f"  Failed: {len(failed)}")
if failed:
    print("\n  FAILURES:")
    for f_item in failed:
        print(f"    - {f_item}")
    print("\nRESULT: FAIL")
    sys.exit(1)
else:
    print("\nRESULT: PASS — full stack runs end-to-end without ML dependencies")
    sys.exit(0)
