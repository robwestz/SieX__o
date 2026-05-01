"""Phase 2 first-commit tests — engine round-trip against graphify-5.

Contract under test: KnowledgeGraphEngine.ingest_file(path) extracts a Python
file via graphify-5's tree-sitter pipeline, merges into graph.json, and exposes
the resulting nodes via .query(). One file in, one query out.
"""
from __future__ import annotations

import json
from pathlib import Path

from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine

SAMPLE_PY = """\
def hello_world():
    return 42


def goodbye_world():
    hello_world()
    return 0
"""


def test_ingest_file_writes_node_for_function_into_graph_json(tmp_path: Path) -> None:
    src = tmp_path / "sample.py"
    src.write_text(SAMPLE_PY, encoding="utf-8")
    graph_path = tmp_path / "graph.json"

    engine = KnowledgeGraphEngine(graph_path=str(graph_path))
    node_ids = engine.ingest_file(str(src))

    assert isinstance(node_ids, list) and node_ids, "ingest_file must return >=1 node id"
    assert graph_path.exists(), "graph.json must be persisted after ingest"

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    nodes = data.get("nodes", [])
    labels = [n.get("label", "") for n in nodes]
    assert any("hello_world" in lbl for lbl in labels), (
        f"expected node labelled 'hello_world', got: {labels}"
    )


def test_ingest_text_returns_node_ids_and_writes_graph(tmp_path: Path) -> None:
    graph_path = tmp_path / "graph.json"
    engine = KnowledgeGraphEngine(graph_path=str(graph_path))

    node_ids = engine.ingest_text(SAMPLE_PY, source_name="sample.py")

    assert isinstance(node_ids, list) and node_ids, "ingest_text must return >=1 node id"
    assert graph_path.exists(), "graph.json must be persisted after ingest_text"

    data = json.loads(graph_path.read_text(encoding="utf-8"))
    labels = [n.get("label", "") for n in data.get("nodes", [])]
    assert any("hello_world" in lbl for lbl in labels), (
        f"expected node labelled 'hello_world', got: {labels}"
    )


def test_ingest_text_sanitizes_source_name(tmp_path: Path) -> None:
    graph_path = tmp_path / "graph.json"
    engine = KnowledgeGraphEngine(graph_path=str(graph_path))
    # path-traversal attempt — should not raise, falls back to snippet.py
    node_ids = engine.ingest_text(SAMPLE_PY, source_name="../../evil.py")
    assert isinstance(node_ids, list)


def test_ingest_text_empty_source_name_falls_back(tmp_path: Path) -> None:
    graph_path = tmp_path / "graph.json"
    engine = KnowledgeGraphEngine(graph_path=str(graph_path))
    node_ids = engine.ingest_text(SAMPLE_PY, source_name="")
    assert isinstance(node_ids, list)


def test_query_returns_hit_for_known_function_after_ingest(tmp_path: Path) -> None:
    src = tmp_path / "sample.py"
    src.write_text(SAMPLE_PY, encoding="utf-8")
    graph_path = tmp_path / "graph.json"

    engine = KnowledgeGraphEngine(graph_path=str(graph_path))
    engine.ingest_file(str(src))

    hits = engine.query("hello_world", max_results=5)

    assert isinstance(hits, list) and hits, "query must return >=1 hit"
    top = hits[0]
    assert "hello_world" in (top.get("label") or top.get("node_id") or ""), (
        f"top hit should reference 'hello_world', got: {top}"
    )
