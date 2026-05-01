"""Micro-benchmarks for KnowledgeGraphEngine hot paths.

Run benchmarks with:
    pytest tests/test_engine_benchmarks.py -m benchmark --benchmark-enable

To collect without timing loops (CI gate):
    pytest tests/test_engine_benchmarks.py --benchmark-disable -q

All benchmarks are marked ``benchmark`` so normal ``pytest`` runs skip them by
default (they require ``pytest-benchmark``).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_SMALL_SNIPPET = """\
def add(a, b):
    return a + b


def subtract(a, b):
    return a - b


def multiply(a, b):
    return a * b
"""

_LARGE_SNIPPET_TEMPLATE = "\n\n".join(
    f"def func_{i}(x):\n    return x + {i}" for i in range(100)
)


@pytest.fixture(scope="module")
def engine_with_100_nodes(tmp_path_factory: pytest.TempPathFactory) -> object:
    """Engine pre-seeded with ~100 functions for query benchmarks."""
    from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine

    tmp = tmp_path_factory.mktemp("bench_engine")
    engine = KnowledgeGraphEngine(graph_path=tmp / "graph.json")
    engine.ingest_text(_LARGE_SNIPPET_TEMPLATE, source_name="bench_large.py")
    return engine


@pytest.fixture(scope="module")
def fresh_engine_factory(tmp_path_factory: pytest.TempPathFactory):
    """Factory that returns a new engine backed by a fresh tmp path each call."""
    from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine

    counter = [0]

    def _factory() -> KnowledgeGraphEngine:
        counter[0] += 1
        tmp = tmp_path_factory.mktemp(f"bench_ingest_{counter[0]}")
        return KnowledgeGraphEngine(graph_path=tmp / "graph.json")

    return _factory


# ---------------------------------------------------------------------------
# Benchmark 1: ingest a small snippet
# ---------------------------------------------------------------------------


@pytest.mark.benchmark
def test_bench_ingest_small_snippet(benchmark, fresh_engine_factory) -> None:
    """Benchmark: ingest a short 3-function Python snippet end-to-end."""
    engine = fresh_engine_factory()

    def _run() -> list[str]:
        return engine.ingest_text(_SMALL_SNIPPET, source_name="small.py")

    result = benchmark(_run)
    assert isinstance(result, list), "ingest_text must return a list"


# ---------------------------------------------------------------------------
# Benchmark 2: query on a pre-populated 100-node graph
# ---------------------------------------------------------------------------


@pytest.mark.benchmark
def test_bench_query_simple(benchmark, engine_with_100_nodes) -> None:
    """Benchmark: single-term query on a graph with ~100 nodes."""
    result = benchmark(engine_with_100_nodes.query, "func", max_results=10)
    assert isinstance(result, list), "query must return a list"


# ---------------------------------------------------------------------------
# Benchmark 3: repeated ingest builds cumulative graph (merge path)
# ---------------------------------------------------------------------------


@pytest.mark.benchmark
def test_bench_ingest_merge_five_snippets(benchmark, tmp_path: Path) -> None:
    """Benchmark: five sequential ingests exercising the build_merge hot path."""
    from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine

    engine = KnowledgeGraphEngine(graph_path=tmp_path / "graph.json")
    snippets = [
        f"def batch_{i}_fn():\n    return {i}\n" for i in range(5)
    ]

    def _run() -> None:
        for snip in snippets:
            engine.ingest_text(snip)

    benchmark(_run)
