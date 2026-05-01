"""Plugin registry for the SiE_Xo query post-processing pipeline.

Plugins are discovered from a configurable directory at application startup
and invoked in registration order on each query result list.

Environment variable ``SIEX_PLUGIN_DIR`` overrides the default plugin
directory (``plugins/`` relative to the project root).

Thread safety: :class:`PluginRegistry` is NOT thread-safe.  Register all
plugins at startup (single-threaded) before serving requests.

Typical usage::

    from sie_x_graphify.plugins.registry import PluginRegistry

    registry = PluginRegistry()
    registry.load_directory(Path("plugins"))
    processed = registry.apply_all(raw_hits)
"""
from __future__ import annotations

import importlib.util
import logging
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any

from sie_x_graphify.plugins.base import QueryPlugin

if TYPE_CHECKING:
    pass  # kept for future type-only imports

_log = logging.getLogger(__name__)


class PluginRegistry:
    """Ordered registry of :class:`~sie_x_graphify.plugins.base.QueryPlugin` instances.

    Plugins are executed in the order they were registered.  Any plugin that
    raises an exception is skipped for that call — the original ``hits`` list
    is returned for that step and a ``WARNING`` is emitted to the logger.

    **Writing a plugin** — minimal example::

        from sie_x_graphify.plugins import QueryPlugin, PluginRegistry

        class DedupePlugin:
            name = "dedupe"

            def process(self, hits: list[dict]) -> list[dict]:
                seen: set[str] = set()
                out = []
                for h in hits:
                    if h.get("id") not in seen:
                        seen.add(h["id"])
                        out.append(h)
                return out

        PLUGIN = DedupePlugin()          # module-level sentinel for load_directory

        # manual wiring (or let load_directory do it):
        registry = PluginRegistry()
        registry.register(PLUGIN)
        results = registry.apply_all(raw_hits)
        registry.unregister("dedupe")    # remove when done

    Attributes:
        _plugins: Internal ordered list of registered plugin instances.
    """

    def __init__(self) -> None:
        """Initialise an empty registry."""
        self._plugins: list[QueryPlugin] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register(self, plugin: QueryPlugin) -> None:
        """Add a plugin to the registry.

        The plugin is appended to the end of the execution chain.

        Args:
            plugin: An object that satisfies the
                :class:`~sie_x_graphify.plugins.base.QueryPlugin` protocol.
                Must have a ``name`` attribute and a ``process`` method.

        Raises:
            TypeError: If ``plugin`` does not satisfy the ``QueryPlugin``
                protocol (checked via ``isinstance`` with
                ``@runtime_checkable``).
        """
        if not isinstance(plugin, QueryPlugin):
            raise TypeError(
                f"Object {plugin!r} does not satisfy the QueryPlugin protocol. "
                "It must have a 'name: str' attribute and a 'process(hits) -> list[dict]' method."
            )
        _log.debug("Registering plugin %r", plugin.name)
        self._plugins.append(plugin)

    def apply_all(self, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Run every registered plugin over *hits* in registration order.

        If a plugin raises any exception the WARNING is logged (including the
        exception type) and that plugin's step is skipped — ``hits`` from the
        **previous** step are forwarded unchanged to the next plugin.

        Note: plugins ARE called even when *hits* is empty, because a plugin
        may legitimately produce results from an empty input (e.g. injecting
        default entries).  If no plugins are registered the original list is
        returned as-is.

        Args:
            hits: The raw list of result dictionaries from the query engine.
                May be empty.

        Returns:
            The list of hits after all plugins have been applied (or the
            original list if no plugins are registered / all failed).
        """
        current: list[dict[str, Any]] = hits
        for plugin in self._plugins:
            try:
                result = plugin.process(current)
                current = result
            except Exception as exc:  # noqa: BLE001
                _log.warning(
                    "Plugin %r (%s) raised %s — skipping, returning unmodified hits.",
                    plugin.name,
                    type(plugin).__name__,
                    type(exc).__name__,
                    exc_info=True,
                )
        return current

    def load_directory(self, path: Path) -> None:
        """Discover and register plugins from all ``*.py`` files in *path*.

        A Python file is treated as a plugin module if it exports a
        module-level ``PLUGIN`` attribute that satisfies the
        :class:`~sie_x_graphify.plugins.base.QueryPlugin` protocol.  Files
        without a ``PLUGIN`` attribute are silently skipped (they may be
        helpers or ``__init__.py``).

        Modules are loaded in alphabetical filename order so that registration
        order is deterministic across runs.

        Args:
            path: Directory to scan for ``*.py`` plugin files.  Must exist.

        Raises:
            FileNotFoundError: If *path* does not exist.
            TypeError: If a file exports a ``PLUGIN`` that does not satisfy
                the ``QueryPlugin`` protocol.
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Plugin directory not found: {path}")

        py_files = sorted(path.glob("*.py"))
        _log.info("Loading plugins from %s (%d .py files found)", path, len(py_files))

        for py_file in py_files:
            if py_file.name.startswith("_"):
                _log.debug("Skipping private file %s", py_file.name)
                continue

            module = _load_module_from_file(py_file)
            if module is None:
                continue  # import error already logged

            if not hasattr(module, "PLUGIN"):
                _log.debug("File %s has no PLUGIN attribute — skipping", py_file.name)
                continue

            plugin_obj = module.PLUGIN
            try:
                self.register(plugin_obj)
                _log.info("Loaded plugin %r from %s", plugin_obj.name, py_file.name)
            except TypeError:
                _log.warning(
                    "PLUGIN in %s does not satisfy QueryPlugin protocol — skipping.",
                    py_file.name,
                    exc_info=True,
                )

    def unregister(self, name: str) -> bool:
        """Remove the first registered plugin whose ``name`` matches *name*.

        Args:
            name: The plugin name to look up (as returned by ``plugin.name``).

        Returns:
            ``True`` if a plugin was removed, ``False`` if no plugin with that
            name was found.
        """
        for i, plugin in enumerate(self._plugins):
            if plugin.name == name:
                removed = self._plugins.pop(i)
                _log.debug("Unregistered plugin %r", removed.name)
                return True
        _log.debug("unregister(%r): no plugin with that name found", name)
        return False

    def clear(self) -> None:
        """Remove all registered plugins.

        Primarily useful in test tear-down when a shared registry is used.
        After this call ``len(registry) == 0``.
        """
        count = len(self._plugins)
        self._plugins.clear()
        _log.debug("PluginRegistry cleared (%d plugin(s) removed)", count)

    def list_plugins(self) -> list[str]:
        """Return the names of all registered plugins in registration order.

        Returns:
            A new list of plugin name strings.  Mutating the returned list has
            no effect on the registry.
        """
        return [p.name for p in self._plugins]

    # ------------------------------------------------------------------
    # Introspection helpers
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        """Return the number of registered plugins."""
        return len(self._plugins)

    def __repr__(self) -> str:  # pragma: no cover
        names = [p.name for p in self._plugins]
        return f"PluginRegistry(plugins={names!r})"


# ---------------------------------------------------------------------------
# Module-private helpers
# ---------------------------------------------------------------------------


def _load_module_from_file(path: Path) -> ModuleType | None:
    """Load a Python source file as a module without adding it to ``sys.modules``.

    Args:
        path: Absolute or relative path to the ``.py`` file.

    Returns:
        The loaded :class:`types.ModuleType`, or ``None`` if loading failed.
    """
    module_name = f"_siex_plugin_{path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        _log.warning("Cannot create module spec for %s — skipping.", path)
        return None
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)  # type: ignore[union-attr]
    except Exception:  # noqa: BLE001
        _log.warning("Failed to import plugin file %s — skipping.", path, exc_info=True)
        return None
    return module
