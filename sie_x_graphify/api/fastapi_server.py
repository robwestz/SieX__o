"""
Main FastAPI Server - SiE_Xo + GraphifyLabs Unified API

This module provides the main API server that combines semantic intelligence
with knowledge graph capabilities in a unified interface.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel
import uvicorn

from ..core.knowledge_graph import KnowledgeGraphEngine
from ..core.semantic_engine import SemanticIntelligenceEngine, ExtractionOptions


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Request/Response Models
class ExtractRequest(BaseModel):
    text: str
    options: Optional[Dict[str, Any]] = None


class AddToGraphRequest(BaseModel):
    content: str
    content_type: str
    source_path: str
    metadata: Optional[Dict[str, Any]] = None


class UnifiedQueryRequest(BaseModel):
    query: str
    max_results: int = 10
    include_graph_paths: bool = True
    content_types: Optional[List[str]] = None


class WatchRequest(BaseModel):
    directory_path: str
    file_patterns: Optional[List[str]] = None


# Global instances
semantic_engine: SemanticIntelligenceEngine = None
graph_engine: KnowledgeGraphEngine = None
watch_sessions: Dict[str, asyncio.Task] = {}


def get_semantic_engine() -> SemanticIntelligenceEngine:
    """Get semantic engine instance."""
    global semantic_engine
    if semantic_engine is None:
        semantic_engine = SemanticIntelligenceEngine()
    return semantic_engine


def get_graph_engine() -> KnowledgeGraphEngine:
    """Get graph engine instance."""
    global graph_engine
    if graph_engine is None:
        graph_engine = KnowledgeGraphEngine()
    return graph_engine


# Create FastAPI app
app = FastAPI(
    title="SiE_Xo Graphify API",
    description="Enterprise Knowledge Graph Intelligence API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


# Health endpoints
@app.get("/api/v1/health")
async def health_check():
    """Health check for all systems."""
    semantic_engine = get_semantic_engine()
    graph_engine = get_graph_engine()
    
    semantic_metrics = semantic_engine.get_metrics()
    graph_stats = graph_engine.get_statistics()
    
    return {
        "status": "healthy",
        "version": "0.1.0",
        "systems": {
            "semantic_engine": {
                "status": "running",
                "extractions_performed": semantic_metrics["extractions_performed"],
                "cache_hits": semantic_metrics["cache_hits"],
                "average_processing_time": semantic_metrics["average_processing_time"]
            },
            "graph_engine": {
                "status": "running",
                "total_nodes": graph_stats["nodes"]["total"],
                "total_edges": graph_stats["edges"]["total"],
                "graph_density": graph_stats["graph_metrics"]["density"]
            }
        }
    }


# Semantic endpoints
@app.post("/api/v1/semantic/extract")
async def extract_semantic(request: ExtractRequest):
    """Extract semantic information from text."""
    try:
        semantic_engine = get_semantic_engine()
        
        # Convert dict options to ExtractionOptions if provided
        options = None
        if request.options:
            options = ExtractionOptions(**request.options)
        
        keywords = await semantic_engine.extract_async(
            text=request.text,
            options=options
        )
        
        return {
            "keywords": [
                {
                    "text": kw.text,
                    "score": kw.score,
                    "type": kw.type,
                    "confidence": kw.confidence,
                    "semantic_cluster": kw.semantic_cluster,
                    "metadata": kw.metadata
                }
                for kw in keywords
            ],
            "processing_time": semantic_engine.get_metrics()["average_processing_time"]
        }
    
    except Exception as e:
        logger.error(f"Semantic extraction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/semantic/metrics")
async def get_semantic_metrics():
    """Get semantic engine performance metrics."""
    semantic_engine = get_semantic_engine()
    return semantic_engine.get_metrics()


# Graph endpoints
@app.post("/api/v1/graph/add")
async def add_to_graph(request: AddToGraphRequest):
    """Add content to the knowledge graph."""
    try:
        graph_engine = get_graph_engine()
        
        node_id = await graph_engine.add_content(
            content=request.content,
            content_type=request.content_type,
            source_path=request.source_path,
            metadata=request.metadata
        )
        
        return {
            "node_id": node_id,
            "status": "added",
            "message": f"Content added to graph with node ID: {node_id}"
        }
    
    except Exception as e:
        logger.error(f"Graph addition error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/graph/query")
async def query_graph(request: UnifiedQueryRequest):
    """Query the knowledge graph."""
    try:
        graph_engine = get_graph_engine()
        
        results = await graph_engine.query_graph(
            query=request.query,
            max_depth=3,
            min_similarity=0.5
        )
        
        return results
    
    except Exception as e:
        logger.error(f"Graph query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/graph/statistics")
async def get_graph_statistics():
    """Get knowledge graph statistics."""
    try:
        graph_engine = get_graph_engine()
        return graph_engine.get_statistics()
    
    except Exception as e:
        logger.error(f"Graph statistics error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Unified endpoints
@app.post("/api/v1/unified/query")
async def unified_query(request: UnifiedQueryRequest):
    """Perform unified query across semantic and graph systems."""
    try:
        semantic_engine = get_semantic_engine()
        graph_engine = get_graph_engine()
        
        # First, extract semantic keywords from query
        keywords = await semantic_engine.extract_async(
            text=request.query,
            top_k=10,
            min_confidence=0.3
        )
        
        # Then, query graph with enhanced query
        graph_results = await graph_engine.query_graph(
            query=request.query,
            max_depth=3,
            min_similarity=0.5
        )
        
        # Combine results
        unified_results = []
        for result in graph_results.get("results", []):
            unified_results.append({
                "content": result["node"]["content"],
                "source_type": result["node"]["type"],
                "source_path": result["node"]["metadata"]["source_path"],
                "relevance_score": result["similarity"],
                "semantic_keywords": [kw.text for kw in keywords],
                "graph_connections": result["connected_nodes"],
                "metadata": result["node"]["metadata"]
            })
        
        # Limit results
        unified_results = unified_results[:request.max_results]
        
        return {
            "query": request.query,
            "results": unified_results,
            "semantic_keywords": [kw.text for kw in keywords],
            "total_results": len(unified_results)
        }
    
    except Exception as e:
        logger.error(f"Unified query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# File watching endpoints
@app.post("/api/v1/watch/start")
async def start_watching(request: WatchRequest, background_tasks: BackgroundTasks):
    """Start watching a directory for real-time graph updates."""
    try:
        import uuid
        
        session_id = str(uuid.uuid4())
        directory_path = Path(request.directory_path)
        
        if not directory_path.exists():
            raise HTTPException(status_code=404, detail="Directory not found")
        
        # Start background watching task
        task = asyncio.create_task(
            watch_directory_task(session_id, directory_path, request.file_patterns)
        )
        watch_sessions[session_id] = task
        
        return {
            "session_id": session_id,
            "directory_path": str(directory_path),
            "status": "watching",
            "message": f"Started watching {directory_path}"
        }
    
    except Exception as e:
        logger.error(f"Watch start error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/watch/stop")
async def stop_watching(session_id: str):
    """Stop watching directory."""
    try:
        if session_id not in watch_sessions:
            raise HTTPException(status_code=404, detail="Watch session not found")
        
        # Cancel the task
        task = watch_sessions.pop(session_id)
        task.cancel()
        
        return {
            "session_id": session_id,
            "status": "stopped",
            "message": "Watching stopped"
        }
    
    except Exception as e:
        logger.error(f"Watch stop error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Background task for file watching
async def watch_directory_task(session_id: str, directory_path: Path, file_patterns: List[str]):
    """Background task to watch directory and update graph."""
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    
    class GraphUpdateHandler(FileSystemEventHandler):
        def __init__(self, graph_engine: KnowledgeGraphEngine):
            self.graph_engine = graph_engine
        
        def on_modified(self, event):
            if not event.is_directory:
                # Add updated file to graph
                try:
                    with open(event.src_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    # Determine content type from file extension
                    suffix = Path(event.src_path).suffix.lower()
                    content_type = {
                        '.py': 'code',
                        '.js': 'code',
                        '.ts': 'code',
                        '.md': 'document',
                        '.txt': 'document',
                        '.json': 'data'
                    }.get(suffix, 'unknown')
                    
                    asyncio.create_task(
                        self.graph_engine.add_content(
                            content=content,
                            content_type=content_type,
                            source_path=str(event.src_path)
                        )
                    )
                    
                except Exception as e:
                    logger.error(f"Error updating graph for {event.src_path}: {e}")
    
    try:
        graph_engine = get_graph_engine()
        event_handler = GraphUpdateHandler(graph_engine)
        observer = Observer()
        observer.schedule(event_handler, str(directory_path), recursive=True)
        observer.start()
        
        logger.info(f"Started watching {directory_path} for session {session_id}")
        
        # Keep watching until cancelled
        while True:
            await asyncio.sleep(1)
    
    except asyncio.CancelledError:
        observer.stop()
        observer.join()
        logger.info(f"Stopped watching {directory_path} for session {session_id}")
    except Exception as e:
        logger.error(f"Watch task error for session {session_id}: {e}")


# Enterprise endpoints (placeholder for future implementation)
@app.get("/api/v1/enterprise/info")
async def get_enterprise_info():
    """Get enterprise configuration and status."""
    return {
        "enterprise_mode": False,
        "features": {
            "team_graphs": False,
            "sso_auth": False,
            "audit_logging": False,
            "role_based_access": False
        },
        "message": "Enterprise features coming soon"
    }


if __name__ == "__main__":
    uvicorn.run(
        "sie_x_graphify.api.fastapi_server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )