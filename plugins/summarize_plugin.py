"""Example plugin — copy this when writing your own.

See ``sie_x_graphify/plugins/registry.py`` for the contract.

This module ships ``SummarizePlugin``, a reference implementation of the
:class:`~sie_x_graphify.plugins.base.QueryPlugin` protocol.  It appends a
``"summary"`` key to every hit dict, containing the first 200 characters of
the hit's ``"label"`` value.  Hits that have no ``"label"`` key receive
``"summary": ""``.

Typical usage::

    from plugins.summarize_plugin import PLUGIN
    from sie_x_graphify.plugins.registry import PluginRegistry

    registry = PluginRegistry()
    registry.register(PLUGIN)
    processed = registry.apply_all(raw_hits)
    # Each hit now contains a "summary" key.
"""
from __future__ import annotations

from sie_x_graphify.plugins.base import QueryPlugin

#: Maximum characters kept in the summary field.
_SUMMARY_MAX_CHARS: int = 200


class SummarizePlugin:
    """Append a ``"summary"`` field to every query hit.

    Satisfies the :class:`~sie_x_graphify.plugins.base.QueryPlugin` protocol.
    The ``"summary"`` value is the first :data:`_SUMMARY_MAX_CHARS` characters
    of the hit's ``"label"`` field, enabling downstream consumers to display a
    short preview without further truncation logic.

    Attributes:
        name: Plugin identifier used in registry listings and log messages.

    Example::

        plugin = SummarizePlugin()
        hits = [{"id": "1", "label": "Hello world"}]
        result = plugin.process(hits)
        # result == [{"id": "1", "label": "Hello world", "summary": "Hello world"}]
    """

    #: Unique identifier for this plugin.
    name: str = "summarize"

    def process(self, hits: list[dict]) -> list[dict]:
        """Add a ``"summary"`` key to each hit in *hits*.

        The summary is the first 200 characters of ``hit["label"]``.  Hits
        that carry no ``"label"`` key receive ``"summary": ""``.  The input
        list is never mutated — a new list of shallow-copied dicts is returned.

        Args:
            hits: Raw list of result dicts from the query engine or the
                previous plugin in the chain.  May be empty.

        Returns:
            A new list of dicts, each extended with a ``"summary": str`` key.
            The list length equals ``len(hits)``.

        Raises:
            This method does not raise intentionally; the registry will catch
            any unexpected exception and fall back to the unmodified hits.
        """
        return [
            {**hit, "summary": (hit.get("label") or "")[:_SUMMARY_MAX_CHARS]}
            for hit in hits
        ]


#: Module-level sentinel consumed by :meth:`PluginRegistry.load_directory`.
PLUGIN: QueryPlugin = SummarizePlugin()
