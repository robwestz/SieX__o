"""
Unified API Client - SiE_Xo + GraphifyLabs Integration

This module provides a unified interface for accessing both semantic intelligence
and knowledge graph capabilities through a single client.
"""

import asyncio
import json
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass

import httpx
from pydantic import BaseModel


@dataclass
class QueryResult:
    """Represents a query result from the unified system."""
    content: str
    source_type: str
    source_path: str
    relevance_score: float
    semantic_keywords: List[str]
    graph_connections: List[Dict[str, Any]]
    metadata: Dict[str, Any]


class UnifiedClient:
    """
    Unified client for SiE_Xo + GraphifyLabs integration.
    
    Provides a single interface for semantic extraction, knowledge graph queries,
    and enterprise features.
    """
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: Optional[str] = None,
        timeout: float = 30.0
    ):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}"} if api_key else {}
        )
    
    async def extract_semantic(
        self,
        text: str,
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Extract semantic information from text.
        
        Args:
            text: Text to analyze
            options: Extraction options
            
        Returns:
            Semantic extraction results
        """
        payload = {
            "text": text,
            "options": options or {}
        }
        
        response = await self.client.post("/api/v1/semantic/extract", json=payload)
        response.raise_for_status()
        
        return response.json()
    
    async def add_to_graph(
        self,
        content: str,
        content_type: str,
        source_path: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Add content to the knowledge graph.
        
        Args:
            content: Content to add
            content_type: Type of content
            source_path: Source identifier
            metadata: Additional metadata
            
        Returns:
            Graph addition results
        """
        payload = {
            "content": content,
            "content_type": content_type,
            "source_path": source_path,
            "metadata": metadata or {}
        }
        
        response = await self.client.post("/api/v1/graph/add", json=payload)
        response.raise_for_status()
        
        return response.json()
    
    async def query_unified(
        self,
        query: str,
        max_results: int = 10,
        include_graph_paths: bool = True,
        content_types: Optional[List[str]] = None
    ) -> List[QueryResult]:
        """
        Perform unified query across semantic and graph systems.
        
        Args:
            query: Search query
            max_results: Maximum number of results
            include_graph_paths: Whether to include graph traversal paths
            content_types: Filter by content types
            
        Returns:
            List of unified query results
        """
        payload = {
            "query": query,
            "max_results": max_results,
            "include_graph_paths": include_graph_paths,
            "content_types": content_types
        }
        
        response = await self.client.post("/api/v1/unified/query", json=payload)
        response.raise_for_status()
        
        data = response.json()
        results = []
        
        for result_data in data.get("results", []):
            result = QueryResult(
                content=result_data["content"],
                source_type=result_data["source_type"],
                source_path=result_data["source_path"],
                relevance_score=result_data["relevance_score"],
                semantic_keywords=result_data.get("semantic_keywords", []),
                graph_connections=result_data.get("graph_connections", []),
                metadata=result_data.get("metadata", {})
            )
            results.append(result)
        
        return results
    
    async def get_graph_statistics(self) -> Dict[str, Any]:
        """Get knowledge graph statistics."""
        response = await self.client.get("/api/v1/graph/statistics")
        response.raise_for_status()
        
        return response.json()
    
    async def get_semantic_metrics(self) -> Dict[str, Any]:
        """Get semantic engine metrics."""
        response = await self.client.get("/api/v1/semantic/metrics")
        response.raise_for_status()
        
        return response.json()
    
    async def watch_directory(
        self,
        directory_path: str,
        file_patterns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Start watching a directory for real-time graph updates.
        
        Args:
            directory_path: Path to watch
            file_patterns: File patterns to include
            
        Returns:
            Watch session information
        """
        payload = {
            "directory_path": directory_path,
            "file_patterns": file_patterns or ["*.py", "*.md", "*.txt", "*.json"]
        }
        
        response = await self.client.post("/api/v1/watch/start", json=payload)
        response.raise_for_status()
        
        return response.json()
    
    async def stop_watching(self, session_id: str) -> Dict[str, Any]:
        """Stop watching directory."""
        payload = {"session_id": session_id}
        
        response = await self.client.post("/api/v1/watch/stop", json=payload)
        response.raise_for_status()
        
        return response.json()
    
    async def get_enterprise_info(self) -> Dict[str, Any]:
        """Get enterprise configuration and status."""
        response = await self.client.get("/api/v1/enterprise/info")
        response.raise_for_status()
        
        return response.json()
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on all systems."""
        response = await self.client.get("/api/v1/health")
        response.raise_for_status()
        
        return response.json()
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()


# Convenience functions for quick usage
async def quick_semantic_extract(text: str, base_url: str = "http://localhost:8000") -> Dict[str, Any]:
    """Quick semantic extraction without full client setup."""
    async with UnifiedClient(base_url) as client:
        return await client.extract_semantic(text)


async def quick_graph_query(
    query: str, 
    base_url: str = "http://localhost:8000",
    max_results: int = 10
) -> List[QueryResult]:
    """Quick graph query without full client setup."""
    async with UnifiedClient(base_url) as client:
        return await client.query_unified(query, max_results=max_results)