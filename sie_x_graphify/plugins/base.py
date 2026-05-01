"""Base protocol for SiE_Xo query pipeline plugins.

A *QueryPlugin* is any object that satisfies this :class:`typing.Protocol`.
Third-party code can implement the protocol without subclassing anything —
duck-typing is sufficient. The ``@runtime_checkable`` decorator enables
``isinstance(obj, QueryPlugin)`` checks at load time.

Example::

    class MyPlugin:
        name = "my-plugin"

        def process(self, hits: list[dict]) -> list[dict]:
            # annotate each hit with a custom score field
            return [{**h, "custom_score": 1.0} for h in hits]

    PLUGIN = MyPlugin()
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class QueryPlugin(Protocol):
    """Typed protocol for post-processing query result lists.

    Implementers **must** expose:

    * ``name`` — a non-empty string identifier used in log messages and
      registry listings.  It must be a class or instance attribute (not a
      property that raises).
    * :meth:`process` — called with the raw hit list produced by the engine;
      returns the (possibly mutated) list to pass to the next plugin or the
      HTTP response.

    Raises:
        Any exception raised inside ``process`` is caught by
        :class:`~sie_x_graphify.plugins.registry.PluginRegistry`; it is
        logged at ``WARNING`` level and the original hits are returned
        unchanged.
    """

    #: Unique human-readable identifier for this plugin, e.g. ``"dedupe-plugin"``.
    name: str

    def process(self, hits: list[dict]) -> list[dict]:
        """Post-process a list of query hits.

        Args:
            hits: The raw list of result dictionaries produced by the engine
                (or by the previous plugin in the chain).  Each dict has at
                minimum the keys that :meth:`KnowledgeGraphEngine.query`
                returns.

        Returns:
            A new or mutated list of hit dicts to pass to the next plugin (or
            to the HTTP response layer).  The list length may differ from the
            input.

        Raises:
            Any exception — the registry will catch it and fall back to the
            unmodified ``hits``.
        """
        ...
