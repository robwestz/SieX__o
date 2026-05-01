"""
SIE-X Pipeline — usage examples.

Run from the D:/ parent directory so the sie_x package is importable:

    cd /d/
    python -m sie_x.core.pipeline_example

NOTE: Examples use a mock engine so they run without ML dependencies
(spaCy, FAISS). In production, substitute SimpleSemanticEngine or
SemanticIntelligenceEngine as shown in the commented imports below.
"""

from __future__ import annotations

import asyncio
import sys

sys.path.insert(0, "D:/")

from sie_x.core.models import Keyword
from sie_x.core.pipeline import (
    AuditStep,
    ExplainStep,
    ExportStep,
    ExtractStep,
    Pipeline,
    TelemetryStep,
    TransformStep,
)

# ---- Production engines (require spaCy + optional GPU deps) ----
# from sie_x.core.simple_engine import SimpleSemanticEngine
# from sie_x.core.engine import SemanticIntelligenceEngine

SAMPLE_TEXT = (
    "Machine learning and artificial intelligence are transforming the software "
    "industry. Python remains the dominant language for data science workflows, "
    "while Rust is gaining traction in high-performance systems programming."
)


# ---------------------------------------------------------------------------
# Mock engine — no ML deps; used so the example file runs anywhere
# ---------------------------------------------------------------------------

class _MockEngine:
    """
    Lightweight stand-in that returns hand-crafted Keyword objects.
    Replace with SimpleSemanticEngine for real extraction.
    """

    def extract(self, text: str, top_k: int = 10):
        mock_kws = [
            Keyword(text="machine learning", score=0.92, type="CONCEPT", count=2, confidence=0.95),
            Keyword(text="artificial intelligence", score=0.88, type="CONCEPT", count=1, confidence=0.90),
            Keyword(text="Python", score=0.80, type="ORG", count=1, confidence=0.85),
            Keyword(text="data science", score=0.75, type="CONCEPT", count=1, confidence=0.82),
            Keyword(text="Rust", score=0.70, type="ORG", count=1, confidence=0.78),
            Keyword(text="software industry", score=0.65, type="CONCEPT", count=1, confidence=0.74),
        ]
        return mock_kws[:top_k]


# ---------------------------------------------------------------------------
# Example 1 — Minimal pipeline (extract only)
# ---------------------------------------------------------------------------

def example_minimal() -> None:
    print("\n=== Example 1: Minimal pipeline ===")
    engine = _MockEngine()
    result = (
        Pipeline("minimal")
        .add_step(ExtractStep(engine, top_k=5))
        .run_sync(SAMPLE_TEXT)
    )
    print(f"Steps executed : {result.steps_executed}")
    print(f"Keywords found : {len(result.keywords)}")
    for kw in result.keywords:
        print(f"  {kw.text:<35s}  score={kw.score:.3f}  type={kw.type}")
    if result.errors:
        print(f"Non-fatal notes: {result.errors}")


# ---------------------------------------------------------------------------
# Example 2 — Full pipeline (all optional steps attempted)
# ---------------------------------------------------------------------------

def example_full() -> None:
    print("\n=== Example 2: Full pipeline (optional steps skip gracefully) ===")
    engine = _MockEngine()

    result = (
        Pipeline("full-pipeline")
        .add_step(ExtractStep(engine, top_k=10))
        # ExplainStep: skipped — no explainer instance supplied
        .add_step(ExplainStep(explainer=None))
        # AuditStep: skipped — no AuditManager supplied
        .add_step(AuditStep(audit_manager=None))
        # TelemetryStep: skipped if prometheus_client is not installed
        .add_step(TelemetryStep())
        # ExportStep: always runs — no deps
        .add_step(ExportStep())
        .run_sync(SAMPLE_TEXT, language="en")
    )

    print(f"Steps executed : {result.steps_executed}")
    print(f"Keywords found : {len(result.keywords)}")
    print(f"Audit ID       : {result.audit_id}")
    print(f"Timings        : { {k: f'{v:.4f}s' for k, v in result.timings.items()} }")
    if result.errors:
        print(f"Non-fatal notes:")
        for note in result.errors:
            print(f"  - {note}")


# ---------------------------------------------------------------------------
# Example 3 — pipeline.describe()
# ---------------------------------------------------------------------------

def example_describe() -> None:
    print("\n=== Example 3: pipeline.describe() ===")
    engine = _MockEngine()
    p = (
        Pipeline("described-pipeline")
        .add_step(ExtractStep(engine, top_k=8))
        .add_step(ExplainStep(explainer=None))
        .add_step(AuditStep(audit_manager=None))
        .add_step(TelemetryStep())
        .add_step(ExportStep())
    )
    print(p.describe())


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    example_minimal()
    example_full()
    example_describe()
