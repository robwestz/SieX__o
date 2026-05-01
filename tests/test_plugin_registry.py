"""Tests for sie_x_graphify.plugins — QueryPlugin protocol and PluginRegistry.

Covers:
- Register and apply a single plugin
- apply_all preserves registration order (two-plugin chain)
- load_directory discovers a plugin file
- Invalid plugin (missing name) raises TypeError on register
- apply_all on empty hits returns empty list
- Plugin raising an exception is caught; hits passed through unchanged
- load_directory on non-existent path raises FileNotFoundError
- isinstance(obj, QueryPlugin) works at runtime (@runtime_checkable)
"""
from __future__ import annotations

import logging
import textwrap
from pathlib import Path
from typing import Any

import pytest

from sie_x_graphify.plugins.base import QueryPlugin
from sie_x_graphify.plugins.registry import PluginRegistry

# ---------------------------------------------------------------------------
# Minimal concrete plugin helpers
# ---------------------------------------------------------------------------


class _TagPlugin:
    """Appends a tag key to every hit dict."""

    def __init__(self, tag: str) -> None:
        self.name: str = f"tag-plugin-{tag}"
        self._tag = tag

    def process(self, hits: list[dict]) -> list[dict]:  # noqa: D401
        return [{**h, "tag": self._tag} for h in hits]


class _OrderTrackerPlugin:
    """Records call order into a shared list then passes hits through."""

    def __init__(self, label: str, order_log: list[str]) -> None:
        self.name: str = f"tracker-{label}"
        self._label = label
        self._log = order_log

    def process(self, hits: list[dict]) -> list[dict]:  # noqa: D401
        self._log.append(self._label)
        return hits


class _BrokenPlugin:
    """Always raises RuntimeError from process()."""

    name: str = "broken-plugin"

    def process(self, hits: list[dict]) -> list[dict]:  # noqa: D401
        raise RuntimeError("intentional failure")


class _NoNameObj:
    """Missing 'name' attribute — must fail isinstance check."""

    def process(self, hits: list[dict]) -> list[dict]:  # noqa: D401
        return hits


# ---------------------------------------------------------------------------
# Test: isinstance works (runtime_checkable)
# ---------------------------------------------------------------------------


def test_query_plugin_isinstance_valid() -> None:
    """A conforming object is recognised by isinstance at runtime."""
    plugin = _TagPlugin("x")
    assert isinstance(plugin, QueryPlugin)


def test_query_plugin_isinstance_invalid() -> None:
    """An object missing 'name' is NOT an instance of QueryPlugin."""
    assert not isinstance(_NoNameObj(), QueryPlugin)


# ---------------------------------------------------------------------------
# Test: register + apply single plugin
# ---------------------------------------------------------------------------


def test_register_and_apply_single_plugin() -> None:
    """A registered plugin's process() is called and its output returned."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("hello"))

    hits: list[dict[str, Any]] = [{"id": "1"}, {"id": "2"}]
    result = registry.apply_all(hits)

    assert len(result) == 2
    assert all(h["tag"] == "hello" for h in result)


# ---------------------------------------------------------------------------
# Test: registration order preserved (two plugins)
# ---------------------------------------------------------------------------


def test_apply_all_preserves_registration_order() -> None:
    """Plugins are called in registration order, not reverse or random."""
    call_order: list[str] = []
    registry = PluginRegistry()
    registry.register(_OrderTrackerPlugin("first", call_order))
    registry.register(_OrderTrackerPlugin("second", call_order))

    registry.apply_all([{"id": "x"}])

    assert call_order == ["first", "second"]


def test_apply_all_two_plugins_chain_output() -> None:
    """Each plugin receives the output of the previous plugin."""
    registry = PluginRegistry()
    # first plugin adds key 'a', second adds key 'b'

    class _AddA:
        name = "add-a"

        def process(self, hits: list[dict]) -> list[dict]:
            return [{**h, "a": 1} for h in hits]

    class _AddB:
        name = "add-b"

        def process(self, hits: list[dict]) -> list[dict]:
            # must see 'a' added by first plugin
            assert all("a" in h for h in hits), "Chain broken: 'a' key missing"
            return [{**h, "b": 2} for h in hits]

    registry.register(_AddA())
    registry.register(_AddB())

    result = registry.apply_all([{"id": "1"}])
    assert result[0]["a"] == 1
    assert result[0]["b"] == 2


# ---------------------------------------------------------------------------
# Test: apply_all on empty hits returns empty list
# ---------------------------------------------------------------------------


def test_apply_all_empty_hits_returns_empty() -> None:
    """apply_all([]) returns [] regardless of registered plugins."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("irrelevant"))
    assert registry.apply_all([]) == []


# ---------------------------------------------------------------------------
# Test: invalid plugin raises TypeError on register
# ---------------------------------------------------------------------------


def test_register_invalid_plugin_raises_type_error() -> None:
    """Registering an object missing 'name' raises TypeError."""
    registry = PluginRegistry()
    with pytest.raises(TypeError, match="QueryPlugin protocol"):
        registry.register(_NoNameObj())  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Test: exception in plugin is caught, hits passed through unchanged
# ---------------------------------------------------------------------------


def test_apply_all_plugin_exception_caught_hits_unchanged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A plugin that raises must not propagate; WARNING logged; hits unchanged."""
    registry = PluginRegistry()
    registry.register(_BrokenPlugin())

    original_hits: list[dict[str, Any]] = [{"id": "safe"}]

    with caplog.at_level(logging.WARNING, logger="sie_x_graphify.plugins.registry"):
        result = registry.apply_all(original_hits)

    assert result == original_hits
    assert any("broken-plugin" in r.message for r in caplog.records)
    assert any(r.levelname == "WARNING" for r in caplog.records)


# ---------------------------------------------------------------------------
# Test: load_directory discovers a plugin file
# ---------------------------------------------------------------------------


def test_load_directory_discovers_plugin(tmp_path: Path) -> None:
    """A .py file exporting PLUGIN is loaded and registered automatically."""
    plugin_src = textwrap.dedent(
        """\
        class _HelloPlugin:
            name = "hello-from-file"

            def process(self, hits):
                return [{**h, "loaded": True} for h in hits]

        PLUGIN = _HelloPlugin()
        """
    )
    (tmp_path / "hello_plugin.py").write_text(plugin_src, encoding="utf-8")

    registry = PluginRegistry()
    registry.load_directory(tmp_path)

    assert len(registry) == 1
    result = registry.apply_all([{"id": "t"}])
    assert result[0]["loaded"] is True


# ---------------------------------------------------------------------------
# Test: load_directory on non-existent path raises FileNotFoundError
# ---------------------------------------------------------------------------


def test_load_directory_nonexistent_raises(tmp_path: Path) -> None:
    """load_directory must raise FileNotFoundError for a missing directory."""
    missing = tmp_path / "does_not_exist"
    registry = PluginRegistry()
    with pytest.raises(FileNotFoundError):
        registry.load_directory(missing)


# ---------------------------------------------------------------------------
# Test: load_directory skips files without PLUGIN attribute
# ---------------------------------------------------------------------------


def test_load_directory_skips_file_without_plugin_attr(tmp_path: Path) -> None:
    """A .py file without a PLUGIN attribute is skipped silently."""
    (tmp_path / "helper.py").write_text("SOME_CONST = 42\n", encoding="utf-8")
    registry = PluginRegistry()
    registry.load_directory(tmp_path)
    assert len(registry) == 0


# ---------------------------------------------------------------------------
# Test: load_directory skips private (underscore-prefixed) files
# ---------------------------------------------------------------------------


def test_load_directory_skips_private_files(tmp_path: Path) -> None:
    """Files starting with '_' (e.g. __init__.py) are skipped."""
    private_src = textwrap.dedent(
        """\
        class _P:
            name = "private"
            def process(self, hits):
                return hits
        PLUGIN = _P()
        """
    )
    (tmp_path / "_private_plugin.py").write_text(private_src, encoding="utf-8")
    registry = PluginRegistry()
    registry.load_directory(tmp_path)
    assert len(registry) == 0


# ---------------------------------------------------------------------------
# Test: apply_all with empty hits still calls plugins (r2 fix)
# ---------------------------------------------------------------------------


def test_apply_all_empty_hits_calls_plugins() -> None:
    """Plugins are invoked even when hits is [], so they can inject defaults."""

    class _InjectPlugin:
        name = "inject-plugin"

        def process(self, hits: list[dict]) -> list[dict]:
            # A plugin that injects a default entry when input is empty
            if not hits:
                return [{"default": True}]
            return hits

    registry = PluginRegistry()
    registry.register(_InjectPlugin())
    result = registry.apply_all([])
    assert result == [{"default": True}]


def test_apply_all_empty_hits_no_plugins_returns_empty() -> None:
    """apply_all([]) with no plugins registered still returns []."""
    registry = PluginRegistry()
    assert registry.apply_all([]) == []


# ---------------------------------------------------------------------------
# Test: list_plugins() introspection (r2 addition)
# ---------------------------------------------------------------------------


def test_list_plugins_returns_names_in_order() -> None:
    """list_plugins() returns plugin names in registration order."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("alpha"))
    registry.register(_TagPlugin("beta"))
    assert registry.list_plugins() == ["tag-plugin-alpha", "tag-plugin-beta"]


def test_list_plugins_is_a_copy() -> None:
    """Mutating the list returned by list_plugins() does not affect the registry."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("x"))
    names = registry.list_plugins()
    names.clear()
    assert len(registry) == 1


def test_list_plugins_empty_registry() -> None:
    """list_plugins() on an empty registry returns an empty list."""
    assert PluginRegistry().list_plugins() == []


# ---------------------------------------------------------------------------
# Test: clear() (r2 addition)
# ---------------------------------------------------------------------------


def test_clear_removes_all_plugins() -> None:
    """clear() removes every registered plugin from the registry."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("a"))
    registry.register(_TagPlugin("b"))
    assert len(registry) == 2
    registry.clear()
    assert len(registry) == 0


def test_clear_idempotent_on_empty_registry() -> None:
    """Calling clear() on an already-empty registry is a no-op."""
    registry = PluginRegistry()
    registry.clear()
    assert len(registry) == 0


# ---------------------------------------------------------------------------
# Test: unregister() (r2 addition)
# ---------------------------------------------------------------------------


def test_unregister_removes_named_plugin() -> None:
    """unregister() removes the plugin with the given name and returns True."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("remove-me"))
    assert len(registry) == 1
    removed = registry.unregister("tag-plugin-remove-me")
    assert removed is True
    assert len(registry) == 0


def test_unregister_unknown_name_returns_false() -> None:
    """unregister() returns False when no plugin with that name is found."""
    registry = PluginRegistry()
    assert registry.unregister("ghost") is False


def test_unregister_preserves_other_plugins() -> None:
    """unregister() removes only the named plugin, leaving others intact."""
    registry = PluginRegistry()
    registry.register(_TagPlugin("keep"))
    registry.register(_TagPlugin("remove"))
    registry.unregister("tag-plugin-remove")
    assert registry.list_plugins() == ["tag-plugin-keep"]


# ---------------------------------------------------------------------------
# Test: warning log includes exception type (r2 improvement)
# ---------------------------------------------------------------------------


def test_apply_all_warning_includes_exception_type(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The WARNING message includes the exception class name for triage."""
    registry = PluginRegistry()
    registry.register(_BrokenPlugin())

    with caplog.at_level(logging.WARNING, logger="sie_x_graphify.plugins.registry"):
        registry.apply_all([{"id": "x"}])

    # The log message must mention the exception type 'RuntimeError'
    assert any("RuntimeError" in r.message for r in caplog.records)
