"""
SiE_Xo Graphify: Enterprise Knowledge Graph Intelligence

Combining SiE_Xo semantic intelligence engine with GraphifyLabs knowledge graph technology.
"""

__version__ = "0.1.0"
__author__ = "Robin West"

# Bootstrap: vendored graphify-5/ on sys.path so `import graphify` works
# under any Python entry-point (uvicorn, pytest, REPL) without requiring a
# separate `pip install -e graphify-5/`. Mirrors tests/conftest.py.
# Must run BEFORE the KnowledgeGraphEngine import below.
import sys as _sys
from pathlib import Path as _Path

_VENDORED_GRAPHIFY = _Path(__file__).resolve().parent.parent / "graphify-5"
if _VENDORED_GRAPHIFY.is_dir() and str(_VENDORED_GRAPHIFY) not in _sys.path:
    _sys.path.insert(0, str(_VENDORED_GRAPHIFY))

from .core.knowledge_graph import KnowledgeGraphEngine  # noqa: E402

# Orphan demo-scaffold modules deferred per ARCHITECTURE.md conflict points #1, #3:
#   - .core.semantic_engine.SemanticIntelligenceEngine  → use root core.engine instead
#   - .api.unified_client.UnifiedClient                 → use root sdk.python instead
# Importing them here also triggers a name-shadow with HuggingFace `transformers`
# because root transformers/ is on sys.path via tests/conftest.py.

__all__ = [
    "KnowledgeGraphEngine",
]
