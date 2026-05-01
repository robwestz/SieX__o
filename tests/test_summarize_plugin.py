"""Tests for plugins.summarize_plugin — SummarizePlugin reference implementation.

Covers:
- Plugin name is "summarize"
- Summary field added to each hit
- Label truncated at exactly 200 characters
- Hit with no label key gets summary=""
- Single hit handled correctly
- Empty hits list handled gracefully
- Deterministic output (same input → same output)
- isinstance(PLUGIN, QueryPlugin) is True at runtime
- load_directory discovers and registers the plugin
- Input list is not mutated
"""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from typing import Any

from sie_x_graphify.plugins.base import QueryPlugin
from sie_x_graphify.plugins.registry import PluginRegistry

# ---------------------------------------------------------------------------
# Module-level import of the plugin under test
# ---------------------------------------------------------------------------


def _load_summarize_module() -> Any:
    """Load plugins/summarize_plugin.py via importlib (top-level plugins dir)."""
    plugin_path = Path(__file__).parent.parent / "plugins" / "summarize_plugin.py"
    spec = importlib.util.spec_from_file_location("summarize_plugin", plugin_path)
    assert spec is not None and spec.loader is not None, (
        f"Cannot load spec from {plugin_path}"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


_mod = _load_summarize_module()
SummarizePlugin = _mod.SummarizePlugin
PLUGIN = _mod.PLUGIN


# ---------------------------------------------------------------------------
# Test: plugin name
# ---------------------------------------------------------------------------


def test_plugin_name_is_summarize() -> None:
    """SummarizePlugin.name must be the string 'summarize'."""
    plugin = SummarizePlugin()
    assert plugin.name == "summarize"


def test_module_plugin_sentinel_name() -> None:
    """Module-level PLUGIN sentinel must also have name == 'summarize'."""
    assert PLUGIN.name == "summarize"


# ---------------------------------------------------------------------------
# Test: isinstance check (runtime_checkable)
# ---------------------------------------------------------------------------


def test_plugin_isinstance_query_plugin() -> None:
    """PLUGIN must satisfy the QueryPlugin protocol at runtime."""
    assert isinstance(PLUGIN, QueryPlugin)


# ---------------------------------------------------------------------------
# Test: summary field added
# ---------------------------------------------------------------------------


def test_summary_field_added_to_each_hit() -> None:
    """process() adds a 'summary' key to every hit dict."""
    plugin = SummarizePlugin()
    hits: list[dict[str, Any]] = [
        {"id": "1", "label": "alpha"},
        {"id": "2", "label": "beta"},
    ]
    result = plugin.process(hits)

    assert len(result) == 2
    assert result[0]["summary"] == "alpha"
    assert result[1]["summary"] == "beta"


# ---------------------------------------------------------------------------
# Test: truncation at exactly 200 characters
# ---------------------------------------------------------------------------


def test_label_201_chars_truncated_to_200() -> None:
    """A label of 201 characters is truncated to exactly 200 in 'summary'."""
    plugin = SummarizePlugin()
    long_label = "x" * 201
    result = plugin.process([{"id": "t", "label": long_label}])

    assert len(result[0]["summary"]) == 200
    assert result[0]["summary"] == "x" * 200


def test_label_exactly_200_chars_not_truncated() -> None:
    """A label of exactly 200 characters is kept in full."""
    plugin = SummarizePlugin()
    label_200 = "a" * 200
    result = plugin.process([{"id": "t", "label": label_200}])

    assert result[0]["summary"] == label_200


def test_label_shorter_than_200_kept_in_full() -> None:
    """A label shorter than 200 characters appears in full in 'summary'."""
    plugin = SummarizePlugin()
    short = "short label"
    result = plugin.process([{"id": "t", "label": short}])

    assert result[0]["summary"] == short


# ---------------------------------------------------------------------------
# Test: missing / None label key
# ---------------------------------------------------------------------------


def test_missing_label_gives_empty_summary() -> None:
    """A hit with no 'label' key must produce summary='' without raising."""
    plugin = SummarizePlugin()
    result = plugin.process([{"id": "no-label"}])

    assert "summary" in result[0]
    assert result[0]["summary"] == ""


def test_none_label_gives_empty_summary() -> None:
    """A hit with label=None must produce summary='' without raising."""
    plugin = SummarizePlugin()
    result = plugin.process([{"id": "t", "label": None}])

    assert result[0]["summary"] == ""


# ---------------------------------------------------------------------------
# Test: empty hits list
# ---------------------------------------------------------------------------


def test_empty_hits_returns_empty_list() -> None:
    """process([]) must return [] without raising."""
    plugin = SummarizePlugin()
    result = plugin.process([])

    assert result == []


# ---------------------------------------------------------------------------
# Test: single hit
# ---------------------------------------------------------------------------


def test_single_hit_handled() -> None:
    """process() works correctly when the input contains exactly one hit."""
    plugin = SummarizePlugin()
    result = plugin.process([{"id": "only", "label": "sole entry"}])

    assert len(result) == 1
    assert result[0]["summary"] == "sole entry"
    assert result[0]["id"] == "only"


# ---------------------------------------------------------------------------
# Test: deterministic output
# ---------------------------------------------------------------------------


def test_deterministic_output() -> None:
    """Same input always produces identical output (no random/time-based logic)."""
    plugin = SummarizePlugin()
    hits: list[dict[str, Any]] = [
        {"id": "1", "label": "foo"},
        {"id": "2", "label": "bar"},
    ]
    result_a = plugin.process(hits)
    result_b = plugin.process(hits)

    assert result_a == result_b


# ---------------------------------------------------------------------------
# Test: input list not mutated
# ---------------------------------------------------------------------------


def test_input_list_not_mutated() -> None:
    """process() returns a new list; original dicts must be unchanged."""
    plugin = SummarizePlugin()
    original: list[dict[str, Any]] = [{"id": "1", "label": "hello"}]
    original_snapshot = [dict(h) for h in original]

    result = plugin.process(original)

    assert result is not original
    assert original == original_snapshot


# ---------------------------------------------------------------------------
# Test: register-and-apply happy path via PluginRegistry
# ---------------------------------------------------------------------------


def test_register_and_apply_via_registry() -> None:
    """SummarizePlugin integrates correctly with PluginRegistry.apply_all."""
    registry = PluginRegistry()
    registry.register(SummarizePlugin())

    hits: list[dict[str, Any]] = [
        {"id": "a", "label": "Node A"},
        {"id": "b", "label": "Node B"},
    ]
    result = registry.apply_all(hits)

    assert all("summary" in h for h in result)
    assert result[0]["summary"] == "Node A"
    assert result[1]["summary"] == "Node B"


# ---------------------------------------------------------------------------
# Test: load_directory discovers summarize_plugin.py
# ---------------------------------------------------------------------------


def test_load_directory_registers_summarize_plugin(tmp_path: Path) -> None:
    """PluginRegistry.load_directory finds and registers PLUGIN from the file."""
    src = Path(__file__).parent.parent / "plugins" / "summarize_plugin.py"
    shutil.copy(src, tmp_path / "summarize_plugin.py")

    registry = PluginRegistry()
    registry.load_directory(tmp_path)

    assert len(registry) == 1
    assert registry.list_plugins() == ["summarize"]

    result = registry.apply_all([{"id": "x", "label": "loaded label"}])
    assert result[0]["summary"] == "loaded label"
