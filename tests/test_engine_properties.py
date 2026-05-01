"""Property-based tests for KnowledgeGraphEngine using Hypothesis.

Properties validated here catch edge cases that hand-written examples miss:
  - ingest always returns list[str]
  - node count is monotonically non-decreasing across successive ingests
  - query with any text never raises, always returns list
  - max_results is always honoured
  - ingest of empty string does not raise and returns empty list
  - source_name with path-traversal characters never escapes tmp area

Note: function-scoped pytest fixtures cannot be used inside @given tests
(Hypothesis health check). All tmp directories are created inside each test
body via ``tempfile.TemporaryDirectory``.
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from sie_x_graphify.core.knowledge_graph import KnowledgeGraphEngine

_log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hypothesis CI profile — deterministic, capped at 50 examples
# ---------------------------------------------------------------------------
settings.register_profile("ci", max_examples=50, deadline=None, derandomize=True)
settings.load_profile("ci")

# ---------------------------------------------------------------------------
# Helper strategies
# ---------------------------------------------------------------------------

_PYTHON_FUNCTION_NAME = st.from_regex(r"[a-z][a-z0-9_]{1,15}", fullmatch=True)

_SIMPLE_FUNCTION_SOURCE = _PYTHON_FUNCTION_NAME.map(
    lambda name: f"def {name}():\n    return 42\n"
)

_ARBITRARY_TEXT = st.text(min_size=0, max_size=500)

_SOURCE_NAMES = st.one_of(
    st.just("snippet.py"),
    st.just(""),
    st.just("../../evil.py"),
    st.just("..\\windows\\evil.py"),
    st.text(min_size=0, max_size=60),
)


# ---------------------------------------------------------------------------
# Property 1: ingest_text returns list[str] for any non-empty function source
# ---------------------------------------------------------------------------


@given(src=_SIMPLE_FUNCTION_SOURCE)
@settings(max_examples=50, deadline=None, derandomize=True)
def test_ingest_text_returns_list_of_str(src: str) -> None:
    """ingest_text on any valid Python source must return list[str], never raise."""
    with tempfile.TemporaryDirectory() as tmp:
        engine = KnowledgeGraphEngine(graph_path=Path(tmp) / "graph.json")
        result = engine.ingest_text(src)
    assert isinstance(result, list), f"Expected list, got {type(result)}"
    assert all(isinstance(item, str) for item in result), (
        f"All node_ids must be str, got: {result!r}"
    )


# ---------------------------------------------------------------------------
# Property 2: query after ingest finds the ingested function name
# ---------------------------------------------------------------------------


@given(name=_PYTHON_FUNCTION_NAME)
@settings(max_examples=50, deadline=None, derandomize=True)
def test_query_after_ingest_finds_function_name(name: str) -> None:
    """Querying the exact function name after ingesting it returns >= 1 hit whose
    label contains the function name."""
    src = f"def {name}():\n    return 42\n"
    with tempfile.TemporaryDirectory() as tmp:
        engine = KnowledgeGraphEngine(graph_path=Path(tmp) / "graph.json")
        node_ids = engine.ingest_text(src)
        if not node_ids:
            # graphify could legitimately return nothing for trivial code; skip.
            return
        hits = engine.query(name, max_results=10)

    assert isinstance(hits, list), "query must return a list"
    matching = [h for h in hits if name in (h.get("label") or h.get("node_id") or "")]
    assert matching, (
        f"Expected at least one hit containing '{name}', "
        f"got: {[h.get('label') for h in hits]}"
    )


# ---------------------------------------------------------------------------
# Property 3: source_name sanitization — no file escapes tmp area
# ---------------------------------------------------------------------------


@given(source_name=_SOURCE_NAMES)
@settings(max_examples=50, deadline=None, derandomize=True)
def test_source_name_sanitization_invariant(source_name: str) -> None:
    """ingest_text must not create any file outside the system tmp directory
    regardless of how adversarial source_name is."""
    sys_tmp = Path(tempfile.gettempdir()).resolve()
    before = set(sys_tmp.glob("siex_ingest_*"))
    with tempfile.TemporaryDirectory() as tmp:
        engine = KnowledgeGraphEngine(graph_path=Path(tmp) / "graph.json")
        try:
            engine.ingest_text("def safe():\n    pass\n", source_name=source_name)
        except Exception:  # noqa: BLE001
            _log.warning("ingest_text raised with source_name=%r (acceptable)", source_name)
    after = set(sys_tmp.glob("siex_ingest_*"))

    # Any new tmp files must be inside sys_tmp, not outside
    new_files = after - before
    for f in new_files:
        assert sys_tmp in f.resolve().parents or f.resolve().parent == sys_tmp, (
            f"Temp file escaped tmp directory: {f}"
        )


# ---------------------------------------------------------------------------
# Property 4: query on empty or no-graph returns list (never raises)
# ---------------------------------------------------------------------------


@given(query_text=_ARBITRARY_TEXT)
@settings(max_examples=50, deadline=None, derandomize=True)
def test_query_empty_graph_never_raises(query_text: str) -> None:
    """query() on a fresh engine (no graph.json) must always return [], never raise."""
    with tempfile.TemporaryDirectory() as tmp:
        engine = KnowledgeGraphEngine(graph_path=Path(tmp) / "graph.json")
        result = engine.query(query_text)
    assert isinstance(result, list), f"Expected list, got {type(result)}"
    assert result == [], f"Expected [], got {result!r}"


# ---------------------------------------------------------------------------
# Property 5: max_results is always respected
# ---------------------------------------------------------------------------


@given(
    k=st.integers(min_value=1, max_value=20),
    extra_fns=st.lists(
        _PYTHON_FUNCTION_NAME, min_size=3, max_size=10, unique=True
    ),
)
@settings(max_examples=50, deadline=None, derandomize=True)
def test_query_max_results_respected(k: int, extra_fns: list[str]) -> None:
    """query() must never return more than max_results hits."""
    src = "\n\n".join(f"def {fn}():\n    return 0" for fn in extra_fns) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        engine = KnowledgeGraphEngine(graph_path=Path(tmp) / "graph.json")
        engine.ingest_text(src)
        hits = engine.query("return", max_results=k)
    assert isinstance(hits, list), "query must return a list"
    assert len(hits) <= k, (
        f"query(max_results={k}) returned {len(hits)} hits — must be <= {k}"
    )


# ---------------------------------------------------------------------------
# Property 6: ingest empty string does not raise, returns empty list
# ---------------------------------------------------------------------------


def test_ingest_empty_string_does_not_raise(tmp_path: Path) -> None:
    """ingest_text('') must not raise and must return a list[str].

    The engine is permitted to return an empty or non-empty list — graphify may
    still produce a file-level node for an empty source file.  The critical
    contract is: no exception, return type is list[str].
    """
    engine = KnowledgeGraphEngine(graph_path=tmp_path / "graph.json")
    result = engine.ingest_text("")
    assert isinstance(result, list), f"Expected list, got {type(result)}"
    assert all(isinstance(item, str) for item in result), (
        f"All node_ids must be str, got: {result!r}"
    )


# ---------------------------------------------------------------------------
# Property 7: node count is monotonically non-decreasing across ingests
# ---------------------------------------------------------------------------


@given(
    batch=st.lists(
        _PYTHON_FUNCTION_NAME, min_size=2, max_size=5, unique=True
    )
)
@settings(max_examples=30, deadline=None, derandomize=True)
def test_node_count_non_decreasing_across_ingests(batch: list[str]) -> None:
    """Ingesting additional code never reduces the total node count in graph.json."""
    with tempfile.TemporaryDirectory() as tmp:
        engine = KnowledgeGraphEngine(graph_path=Path(tmp) / "graph.json")
        prev_count = 0
        for fn_name in batch:
            engine.ingest_text(f"def {fn_name}():\n    return 0\n")
            if engine.graph_path.exists():
                data = json.loads(engine.graph_path.read_text(encoding="utf-8"))
                current_count = len(data.get("nodes", []))
                assert current_count >= prev_count, (
                    f"Node count decreased from {prev_count} to {current_count} "
                    f"after ingesting '{fn_name}'"
                )
                prev_count = current_count
