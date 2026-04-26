"""
SiE_Xo Graphify: Enterprise Knowledge Graph Intelligence

Combining SiE_Xo semantic intelligence engine with GraphifyLabs knowledge graph technology.
"""

__version__ = "0.1.0"
__author__ = "Robin West"

from .core.knowledge_graph import KnowledgeGraphEngine
from .core.semantic_engine import SemanticIntelligenceEngine
from .api.unified_client import UnifiedClient

__all__ = [
    "KnowledgeGraphEngine",
    "SemanticIntelligenceEngine", 
    "UnifiedClient",
]