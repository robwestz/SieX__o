"""Tests for GraphOptimizer (migrated from root graph/ — see ARCHITECTURE.md #4)."""

from __future__ import annotations

import networkx as nx

from sie_x_graphify.core.graph_optimizer import GraphOptimizer


def test_optimize_returns_graph_with_identical_nodes():
    """optimize() is currently a no-op — must preserve all nodes."""
    g = nx.Graph()
    g.add_nodes_from(["a", "b", "c"])
    g.add_edge("a", "b")

    result = GraphOptimizer().optimize(g)

    assert set(result.nodes) == {"a", "b", "c"}
    assert ("a", "b") in result.edges or ("b", "a") in result.edges


def test_optimize_handles_empty_graph():
    """Pass-through must not fail on empty input."""
    result = GraphOptimizer().optimize(nx.Graph())
    assert len(result.nodes) == 0
    assert len(result.edges) == 0
