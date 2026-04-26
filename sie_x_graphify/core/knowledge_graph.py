"""
Core Knowledge Graph Engine - SiE_Xo + GraphifyLabs Integration

This module combines the semantic intelligence of SiE_Xo with the 
incremental knowledge graph capabilities of GraphifyLabs.
"""

import asyncio
import hashlib
import json
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
from sentence_transformers import SentenceTransformer
import spacy


@dataclass
class GraphNode:
    """Represents a node in the knowledge graph."""
    id: str
    type: str  # code, document, meeting, concept, entity
    content: str
    metadata: Dict[str, Any]
    embeddings: Optional[List[float]] = None
    cluster_id: Optional[int] = None


@dataclass
class GraphEdge:
    """Represents an edge in the knowledge graph."""
    source: str
    target: str
    relationship: str
    weight: float
    metadata: Dict[str, Any]


class KnowledgeGraphEngine:
    """
    Main knowledge graph engine combining SiE_Xo semantic intelligence
    with GraphifyLabs incremental graph capabilities.
    """
    
    def __init__(
        self,
        model_name: str = "all-mpnet-base-v2",
        spacy_model: str = "en_core_web_lg",
        cache_dir: Optional[str] = None
    ):
        self.model = SentenceTransformer(model_name)
        self.nlp = spacy.load(spacy_model)
        self.graph = nx.DiGraph()
        self.nodes: Dict[str, GraphNode] = {}
        self.edges: Dict[str, GraphEdge] = {}
        self.cache_dir = Path(cache_dir) if cache_dir else Path.cwd() / ".graph_cache"
        self.cache_dir.mkdir(exist_ok=True)
        
        # Graph state for incremental updates
        self.node_hashes: Dict[str, str] = {}
        self.edge_hashes: Dict[str, str] = {}
        
    async def add_content(
        self,
        content: str,
        content_type: str,
        source_path: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Add content to the knowledge graph with incremental update support.
        
        Args:
            content: The content to add
            content_type: Type of content (code, document, meeting, etc.)
            source_path: Path or identifier for the content
            metadata: Additional metadata
            
        Returns:
            Node ID of the created/updated node
        """
        # Generate content hash for incremental updates
        content_hash = hashlib.md5(content.encode()).hexdigest()
        node_id = f"{content_type}:{source_path}"
        
        # Check if content has changed
        if node_id in self.node_hashes and self.node_hashes[node_id] == content_hash:
            return node_id  # No update needed
            
        # Extract semantic information
        doc = self.nlp(content)
        entities = [(ent.text, ent.label_) for ent in doc.ents]
        noun_phrases = [chunk.text for chunk in doc.noun_chunks]
        
        # Generate embeddings
        embeddings = self.model.encode(content)
        
        # Create node
        node = GraphNode(
            id=node_id,
            type=content_type,
            content=content,
            metadata={
                "source_path": source_path,
                "entities": entities,
                "noun_phrases": noun_phrases,
                **(metadata or {})
            },
            embeddings=embeddings.tolist()
        )
        
        # Add to graph
        self.graph.add_node(node_id, **node.__dict__)
        self.nodes[node_id] = node
        self.node_hashes[node_id] = content_hash
        
        # Create relationships based on semantic similarity
        await self._create_semantic_relationships(node)
        
        # Save graph state
        await self._save_graph_state()
        
        return node_id
    
    async def _create_semantic_relationships(self, new_node: GraphNode):
        """Create semantic relationships between the new node and existing nodes."""
        if not new_node.embeddings:
            return
            
        for existing_id, existing_node in self.nodes.items():
            if existing_id == new_node.id or not existing_node.embeddings:
                continue
                
            # Calculate semantic similarity
            similarity = self._calculate_similarity(
                new_node.embeddings, 
                existing_node.embeddings
            )
            
            if similarity > 0.7:  # Threshold for semantic similarity
                edge_id = f"{new_node.id}->{existing_id}"
                edge = GraphEdge(
                    source=new_node.id,
                    target=existing_id,
                    relationship="semantic_similarity",
                    weight=similarity,
                    metadata={"similarity_score": similarity}
                )
                
                self.graph.add_edge(edge.source, edge.target, **edge.__dict__)
                self.edges[edge_id] = edge
    
    def _calculate_similarity(self, embeddings1: List[float], embeddings2: List[float]) -> float:
        """Calculate cosine similarity between two embeddings."""
        import numpy as np
        
        emb1 = np.array(embeddings1)
        emb2 = np.array(embeddings2)
        
        dot_product = np.dot(emb1, emb2)
        norm1 = np.linalg.norm(emb1)
        norm2 = np.linalg.norm(emb2)
        
        return dot_product / (norm1 * norm2)
    
    async def query_graph(
        self,
        query: str,
        max_depth: int = 3,
        min_similarity: float = 0.5
    ) -> Dict[str, Any]:
        """
        Query the knowledge graph for relevant information.
        
        Args:
            query: The search query
            max_depth: Maximum depth for graph traversal
            min_similarity: Minimum similarity threshold
            
        Returns:
            Dictionary containing query results and traversal paths
        """
        # Generate query embedding
        query_embedding = self.model.encode(query)
        
        # Find similar nodes
        similar_nodes = []
        for node_id, node in self.nodes.items():
            if not node.embeddings:
                continue
                
            similarity = self._calculate_similarity(
                query_embedding.tolist(),
                node.embeddings
            )
            
            if similarity >= min_similarity:
                similar_nodes.append((node_id, similarity))
        
        # Sort by similarity
        similar_nodes.sort(key=lambda x: x[1], reverse=True)
        
        # Build traversal paths
        results = []
        for node_id, similarity in similar_nodes[:10]:  # Top 10 results
            node = self.nodes[node_id]
            
            # Find connected nodes
            subgraph = self._get_subgraph(node_id, max_depth)
            
            results.append({
                "node": node.__dict__,
                "similarity": similarity,
                "connected_nodes": [
                    {
                        "id": nid,
                        "type": self.nodes[nid].type,
                        "relationship": self.graph[node_id][nid].get("relationship", "unknown")
                    }
                    for nid in subgraph.nodes() if nid != node_id
                ]
            })
        
        return {
            "query": query,
            "results": results,
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges)
        }
    
    def _get_subgraph(self, center_node: str, max_depth: int) -> nx.DiGraph:
        """Get a subgraph around a center node up to max_depth."""
        # Use NetworkX ego_graph for efficient subgraph extraction
        return nx.ego_graph(self.graph, center_node, radius=max_depth, directed=True)
    
    async def _save_graph_state(self):
        """Save graph state for incremental updates."""
        state = {
            "node_hashes": self.node_hashes,
            "edge_hashes": self.edge_hashes,
            "metadata": {
                "total_nodes": len(self.nodes),
                "total_edges": len(self.edges),
                "last_updated": str(asyncio.get_event_loop().time())
            }
        }
        
        state_file = self.cache_dir / "graph_state.json"
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=2)
    
    async def load_graph_state(self):
        """Load graph state for incremental updates."""
        state_file = self.cache_dir / "graph_state.json"
        if state_file.exists():
            with open(state_file, 'r') as f:
                state = json.load(f)
                self.node_hashes = state.get("node_hashes", {})
                self.edge_hashes = state.get("edge_hashes", {})
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get graph statistics and insights."""
        return {
            "nodes": {
                "total": len(self.nodes),
                "by_type": {
                    node_type: len([n for n in self.nodes.values() if n.type == node_type])
                    for node_type in set(node.type for node in self.nodes.values())
                }
            },
            "edges": {
                "total": len(self.edges),
                "by_relationship": {
                    rel: len([e for e in self.edges.values() if e.relationship == rel])
                    for rel in set(edge.relationship for edge in self.edges.values())
                }
            },
            "graph_metrics": {
                "density": nx.density(self.graph),
                "is_connected": nx.is_weakly_connected(self.graph),
                "average_clustering": nx.average_clustering(self.graph.to_undirected())
            }
        }