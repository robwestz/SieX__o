"""
Writer E2E Proof Script

Demonstrates WriterAdapter against all three genres using a MockEngine.
Exit 0 on full PASS, 1 on any FAIL.

Usage:
    python writer_e2e_proof.py
"""

import sys
import traceback

# Ensure sie_x is importable as a package
sys.path.insert(0, "D:/")

passed = []
failed = []
results_log = []


def step(label):
    print(f"\n{'=' * 60}")
    print(f"STEP: {label}")
    print("=" * 60)
    results_log.append(f"\n### {label}")


def ok(msg):
    print(f"  OK  {msg}")
    passed.append(msg)
    results_log.append(f"- OK: {msg}")


def fail(msg, exc=None):
    print(f"  FAIL {msg}")
    if exc:
        traceback.print_exc()
    failed.append(msg)
    results_log.append(f"- FAIL: {msg}")


# ---------------------------------------------------------------------------
# Step 1: MockEngine with 15 diverse keywords
# ---------------------------------------------------------------------------
step("1 — Create MockEngine (15 diverse keywords)")
try:
    from sie_x.core.models import Keyword

    class MockEngine:
        """Returns 15 diverse keywords spanning topics, entities, and stats."""

        KEYWORDS = [
            Keyword(
                text="artificial intelligence",
                score=0.93,
                type="TECHNOLOGY",
                count=4,
                confidence=0.96,
            ),
            Keyword(text="content creation", score=0.88, type="CONCEPT", count=3, confidence=0.91),
            Keyword(text="OpenAI", score=0.85, type="ORG", count=2, confidence=0.97),
            Keyword(
                text="natural language processing",
                score=0.83,
                type="TECHNOLOGY",
                count=2,
                confidence=0.90,
            ),
            Keyword(text="Sam Altman", score=0.79, type="PERSON", count=1, confidence=0.95),
            Keyword(text="GPT-4", score=0.77, type="PRODUCT", count=2, confidence=0.94),
            Keyword(
                text="72% productivity gain", score=0.74, type="STAT", count=1, confidence=0.82
            ),
            Keyword(text="San Francisco", score=0.70, type="LOC", count=1, confidence=0.88),
            Keyword(text="prompt engineering", score=0.68, type="METHOD", count=2, confidence=0.85),
            Keyword(text="writing automation", score=0.65, type="FIELD", count=1, confidence=0.80),
            Keyword(text="content marketing", score=0.63, type="CONCEPT", count=2, confidence=0.78),
            Keyword(text="Anthropic", score=0.61, type="ORG", count=1, confidence=0.97),
            Keyword(
                text="semantic search", score=0.58, type="TECHNOLOGY", count=1, confidence=0.76
            ),
            Keyword(text="editorial calendar", score=0.54, type="TOOL", count=1, confidence=0.72),
            Keyword(text="content strategy", score=0.50, type="CONCEPT", count=1, confidence=0.70),
        ]

        def extract(self, text: str, top_k: int = 15, **kwargs):
            return self.KEYWORDS[:top_k]

    mock_engine = MockEngine()
    sample_kws = mock_engine.extract("test", top_k=15)
    ok(
        f"MockEngine created — {len(sample_kws)} keywords across types: "
        f"{sorted(set(k.type for k in sample_kws))}"
    )
except Exception as e:
    fail("MockEngine creation failed", e)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Step 2: Build Pipeline
# ---------------------------------------------------------------------------
step("2 — Build Pipeline: ExtractStep(mock) → ExportStep")
try:
    from sie_x.core.pipeline import ExportStep, ExtractStep, Pipeline

    pipeline = (
        Pipeline("writer-e2e").add_step(ExtractStep(mock_engine, top_k=15)).add_step(ExportStep())
    )
    ok(f"Pipeline built: {pipeline}")
    issues = pipeline.validate_all()
    if issues:
        fail(f"Pipeline validation issues: {issues}")
    else:
        ok("Pipeline validation passed")
except Exception as e:
    fail("Pipeline construction failed", e)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Step 3: Run pipeline
# ---------------------------------------------------------------------------
step("3 — Run pipeline")
pipeline_result = None
try:
    pipeline_result = pipeline.run_sync(
        "Artificial intelligence is reshaping how content teams work. "
        "OpenAI's GPT-4 and tools from Anthropic enable writers to produce "
        "editorial-quality copy at scale. A recent study by Sam Altman's team "
        "showed a 72% productivity gain when using prompt engineering workflows. "
        "Content marketing and editorial calendars are evolving in San Francisco "
        "and beyond as semantic search and NLP become mainstream capabilities."
    )
    ok(f"Pipeline ran successfully — {len(pipeline_result.keywords)} keywords in result")
    if pipeline_result.errors:
        ok(f"Non-fatal pipeline warnings: {pipeline_result.errors}")
except Exception as e:
    fail("Pipeline.run_sync() failed", e)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Step 4: Test all three genres
# ---------------------------------------------------------------------------
step("4 — WriterAdapter: all three genres")

GENRES = ["guest-post", "long-form-essay", "product-announcement"]
genre_results = {}

try:
    from sie_x.adapters.writer import WriterAdapter

    ok("WriterAdapter imported successfully")
except Exception as e:
    fail("WriterAdapter import failed", e)
    sys.exit(1)

for genre in GENRES:
    step(f"  4.{GENRES.index(genre)+1} — Genre: {genre}")
    try:
        adapter = WriterAdapter(genre=genre)
        ok(f"WriterAdapter(genre={genre!r}) created: {adapter}")

        # adapt()
        output = adapter.adapt(pipeline_result)
        constraint_count = len(output.constraints)
        ok(f"adapt() returned AdapterOutput with {constraint_count} constraint keys")

        # render_prompt()
        rendered = adapter.render_prompt(output)
        rendered_len = len(rendered) if rendered else 0
        ok(f"render_prompt() returned {rendered_len} chars")

        # First structural_scaffolding section title
        scaffolding = output.constraints.get("structural_scaffolding", [])
        first_section = scaffolding[0]["title"] if scaffolding else "MISSING"
        ok(f"structural_scaffolding[0].title = {first_section!r}")

        # Verify required writer-specific keys present
        required_keys = [
            "genre_conventions",
            "anti_detection_rules",
            "source_grounding",
            "structural_scaffolding",
        ]
        missing = [k for k in required_keys if k not in output.constraints]
        if missing:
            fail(f"Missing constraint keys: {missing}")
        else:
            ok("All 4 writer-specific constraint keys present")

        genre_results[genre] = {
            "domain": output.domain,
            "constraint_count": constraint_count,
            "rendered_prompt_length": rendered_len,
            "first_section_title": first_section,
            "scaffolding_sections": len(scaffolding),
            "warnings": output.warnings,
        }

        results_log.append(f"\n**{genre}**")
        results_log.append(f"- Domain: `{output.domain}`")
        results_log.append(f"- Constraint keys: {constraint_count}")
        results_log.append(f"- Rendered prompt: {rendered_len} chars")
        results_log.append(f'- First section: "{first_section}"')
        results_log.append(f"- Structural sections: {len(scaffolding)}")

    except Exception as e:
        fail(f"Genre {genre!r} failed: {e}", e)


# ---------------------------------------------------------------------------
# Step 5: AdapterRegistry.list_domains()
# ---------------------------------------------------------------------------
step("5 — AdapterRegistry.list_domains()")
try:
    # Ensure writer domains are registered by importing the writer module
    import sie_x.adapters.writer  # noqa: F401
    from sie_x.adapters.base import AdapterRegistry

    domains = AdapterRegistry.list_domains()
    ok(f"list_domains() returned {len(domains)} domains: {domains}")

    writer_domains = [d for d in domains if d.startswith("writer-")]
    expected_writer = {"writer-guest-post", "writer-long-form-essay", "writer-product-announcement"}
    missing_domains = expected_writer - set(domains)

    if missing_domains:
        fail(f"Missing writer domains: {missing_domains}")
    else:
        ok(f"All 3 writer-* domains registered: {sorted(writer_domains)}")

    results_log.append("\n**Registry**")
    results_log.append(f"- Total domains: {len(domains)}")
    results_log.append(f"- All domains: {domains}")

except Exception as e:
    fail("AdapterRegistry check failed", e)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
total = len(passed) + len(failed)
verdict = "PASS" if not failed else "FAIL"

summary = f"\n{'=' * 60}\nRESULT: {verdict}  ({len(passed)}/{total} checks passed)"
if failed:
    summary += "\nFailed checks:\n" + "\n".join(f"  - {f}" for f in failed)
print(summary)
results_log.append(summary)

sys.exit(0 if not failed else 1)
