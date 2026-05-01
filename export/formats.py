"""
Export functionality for various formats.
"""

import json
from typing import Any

import networkx as nx
import pandas as pd

from ..core.engine import Keyword


class ExportManager:
    """Handle exports to various formats."""

    @staticmethod
    def to_json(keywords: list[Keyword], metadata: dict[str, Any] = None) -> str:
        """Export to JSON format."""
        data = {"keywords": [kw.to_dict() for kw in keywords], "metadata": metadata or {}}
        return json.dumps(data, indent=2)

    @staticmethod
    def to_csv(keywords: list[Keyword]) -> str:
        """Export to CSV format."""
        df = pd.DataFrame(
            [
                {
                    "text": kw.text,
                    "score": kw.score,
                    "type": kw.type,
                    "count": kw.count,
                    "confidence": kw.confidence,
                    "cluster": kw.semantic_cluster,
                    "related_terms": "; ".join(kw.related_terms),
                }
                for kw in keywords
            ]
        )
        return df.to_csv(index=False)

    @staticmethod
    def to_graphml(keywords: list[Keyword], graph: nx.Graph) -> str:
        """Export semantic graph to GraphML format."""
        # Add node attributes
        for node in graph.nodes():
            keyword = graph.nodes[node]["keyword"]
            graph.nodes[node].update(
                {"label": keyword.text, "score": float(keyword.score), "type": keyword.type}
            )

        return "\n".join(nx.generate_graphml(graph))

    @staticmethod
    def to_embeddings(keywords: list[Keyword]) -> dict[str, list[float]]:
        """Export keyword embeddings for vector databases."""
        embeddings = {}
        for kw in keywords:
            if kw.embeddings is not None:
                embeddings[kw.text] = kw.embeddings.tolist()
        return embeddings
