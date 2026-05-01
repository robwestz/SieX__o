"""KnowledgeGraphEngine — Phase 2 first-commit thin wrapper around graphify-5.

System of record: graph.json on disk. Round-trip is:
    ingest_file: file -> graphify.extract -> graphify.build_merge -> graph.json
    query:       graph.json -> _score_nodes + _bfs -> hits

Deferred to later commits: semantic embeddings, FAISS, Kafka, OIDC, transformers.
See INTEGRATION_INTERFACE.md §7 for the full slice contract.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

import networkx as nx
from graphify.build import build_merge
from graphify.extract import extract as graphify_extract
from networkx.readwrite import json_graph

_log = logging.getLogger(__name__)


class KnowledgeGraphEngine:
    def __init__(self, graph_path: str | Path = "graphify-out/graph.json") -> None:
        self.graph_path = Path(graph_path)

    def ingest_text(self, text: str, source_name: str = "snippet.py") -> list[str]:
        """Write text to a temp file, run ingest_file, return new node_ids."""
        # Sanitize source_name: strip path separators, fall back to snippet.py
        safe_name = source_name.replace("/", "").replace("\\", "").replace("..", "").strip()
        if not safe_name:
            safe_name = "snippet.py"
        # Ensure it ends with .py so tree-sitter picks it up correctly
        if not safe_name.endswith(".py"):
            safe_name = "snippet.py"

        suffix = os.path.splitext(safe_name)[1] or ".py"
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=suffix,
            prefix="siex_ingest_",
            delete=False,
            encoding="utf-8",
        ) as fh:
            fh.write(text)
            tmp_path = Path(fh.name)

        try:
            return self.ingest_file(tmp_path)
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except Exception:  # noqa: BLE001
                _log.debug("Could not remove temp file %s", tmp_path)

    def ingest_file(self, path: str | Path) -> list[str]:
        src = Path(path).resolve()
        extraction = graphify_extract([src], cache_root=src.parent)
        new_node_ids = [n["id"] for n in extraction.get("nodes", []) if "id" in n]
        if not new_node_ids:
            return []
        G = build_merge([extraction], self.graph_path)
        self._write_graph(G)
        return new_node_ids

    def query(
        self,
        query: str,
        *,
        max_results: int = 10,
        max_depth: int = 2,
    ) -> list[dict[str, Any]]:
        from graphify.serve import _bfs, _score_nodes

        if not self.graph_path.exists():
            return []
        G = self._load_graph()
        terms = [t.lower() for t in query.split() if len(t) > 1]
        scored = _score_nodes(G, terms)
        if not scored:
            return []
        seeds = [nid for _, nid in scored[: max_results]]
        _visited, _edges = _bfs(G, seeds, max_depth)
        seed_score = {nid: s for s, nid in scored}
        hits: list[dict[str, Any]] = []
        for nid in seeds:
            d = G.nodes[nid]
            hits.append(
                {
                    "node_id": nid,
                    "label": d.get("label", nid),
                    "source_file": d.get("source_file", ""),
                    "source_location": d.get("source_location"),
                    "file_type": d.get("file_type"),
                    "community": d.get("community"),
                    "lexical_score": seed_score.get(nid),
                    "graph_distance": 0,
                }
            )
            if len(hits) >= max_results:
                break
        return hits

    def _write_graph(self, G: nx.Graph) -> None:
        self.graph_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = json_graph.node_link_data(G, edges="links")
        except TypeError:
            data = json_graph.node_link_data(G)
        self.graph_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _load_graph(self) -> nx.Graph:
        data = json.loads(self.graph_path.read_text(encoding="utf-8"))
        try:
            return json_graph.node_link_graph(data, edges="links")
        except TypeError:
            return json_graph.node_link_graph(data)
