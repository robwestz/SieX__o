"""Plugin package for SiE_Xo knowledge-graph query pipeline.

Exports the public API: ``QueryPlugin`` protocol and ``PluginRegistry``.
"""

from sie_x_graphify.plugins.base import QueryPlugin
from sie_x_graphify.plugins.registry import PluginRegistry

__all__ = ["QueryPlugin", "PluginRegistry"]
