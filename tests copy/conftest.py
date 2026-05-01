"""
Shared fixtures for SIE-X v3 test suite.

All fixtures are session-safe: each yields its value and runs teardown after
the test that requested it completes.  Fixtures that touch global singletons
(config, registry) always reset in teardown so tests don't bleed state.
"""

import sys

# Ensure D:/ is on sys.path — mirrors how production modules load
if "D:/" not in sys.path:
    sys.path.insert(0, "D:/")

import pytest

from sie_x.core.models import Keyword
from sie_x.core.pipeline import PipelineResult


# ---------------------------------------------------------------------------
# mock_engine — a minimal engine that returns fake keywords synchronously
# ---------------------------------------------------------------------------

class _MockEngine:
    """Minimal engine that satisfies ExtractStep without any ML deps."""

    def __init__(self, keywords=None):
        self._keywords = keywords or [
            Keyword(text="machine learning", score=0.90, type="CONCEPT", count=3),
            Keyword(text="neural network", score=0.85, type="CONCEPT", count=2),
            Keyword(text="data pipeline", score=0.75, type="CONCEPT", count=1),
        ]

    def extract(self, text: str, top_k: int = 10):
        return self._keywords[:top_k]


@pytest.fixture
def mock_engine():
    """Return a fake engine that yields 3 keywords without any ML deps."""
    return _MockEngine()


# ---------------------------------------------------------------------------
# mock_pipeline_result — a PipelineResult with 10 diverse keywords
# ---------------------------------------------------------------------------

def _make_diverse_keywords(n: int = 10) -> list[Keyword]:
    items = [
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
    return items[:n]


@pytest.fixture
def mock_pipeline_result():
    """PipelineResult with 10 diverse keywords covering all entity types."""
    return PipelineResult(
        keywords=_make_diverse_keywords(10),
        metadata={"extraction": {"top_k": 10, "keywords_returned": 10}},
        explanations={},
        audit_id=None,
        timings={"ExtractStep": 0.05},
        errors=[],
        pipeline_name="test-pipeline",
        steps_executed=["ExtractStep"],
    )


# ---------------------------------------------------------------------------
# clean_config — resets the config singleton after each test
# ---------------------------------------------------------------------------

@pytest.fixture
def clean_config():
    """Yield nothing; call reset_config() in teardown."""
    yield
    from sie_x.core.config import reset_config
    reset_config()


# ---------------------------------------------------------------------------
# clean_registry — resets the registry singleton after each test
# ---------------------------------------------------------------------------

@pytest.fixture
def clean_registry():
    """Yield nothing; call reset_registry() in teardown."""
    yield
    from sie_x.core.registry import reset_registry
    reset_registry()
