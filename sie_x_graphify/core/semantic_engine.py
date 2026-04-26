"""
Semantic Intelligence Engine - SiE_Xo Core

This module provides the semantic extraction capabilities from the original SiE_Xo project,
adapted for integration with the knowledge graph engine.
"""

import asyncio
import hashlib
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
import time

import spacy
from sentence_transformers import SentenceTransformer
import numpy as np
from pydantic import BaseModel


@dataclass
class Keyword:
    """Represents a extracted keyword/concept."""
    text: str
    score: float
    type: str  # entity, concept, topic
    count: int
    confidence: float
    positions: List[Dict[str, int]]
    related_terms: List[str] = None
    semantic_cluster: Optional[int] = None
    metadata: Dict[str, Any] = None


class ExtractionOptions(BaseModel):
    """Options for semantic extraction."""
    top_k: int = 20
    min_confidence: float = 0.1
    include_entities: bool = True
    include_concepts: bool = True
    language: str = "en"
    enable_clustering: bool = True


class SemanticIntelligenceEngine:
    """
    Semantic intelligence engine from SiE_Xo, adapted for knowledge graph integration.
    
    Provides GPU-accelerated semantic extraction with domain-specific intelligence.
    """
    
    def __init__(
        self,
        model_name: str = "all-mpnet-base-v2",
        spacy_model: str = "en_core_web_lg",
        device: str = "cpu",
        cache_size: int = 1000
    ):
        self.model = SentenceTransformer(model_name, device=device)
        self.nlp = spacy.load(spacy_model)
        self.cache_size = cache_size
        self.embedding_cache = {}
        self.extraction_cache = {}
        
        # Performance metrics
        self.metrics = {
            "extractions_performed": 0,
            "cache_hits": 0,
            "average_processing_time": 0.0
        }
    
    async def extract_async(
        self,
        text: str,
        options: Optional[ExtractionOptions] = None,
        top_k: int = 20,
        min_confidence: float = 0.1,
        include_entities: bool = True,
        include_concepts: bool = True,
        enable_clustering: bool = True
    ) -> List[Keyword]:
        """
        Extract keywords and concepts from text using semantic intelligence.
        
        Args:
            text: Input text to analyze
            options: Extraction options (overrides individual parameters)
            top_k: Maximum number of keywords to return
            min_confidence: Minimum confidence threshold
            include_entities: Whether to include named entities
            include_concepts: Whether to include conceptual keywords
            enable_clustering: Whether to enable semantic clustering
            
        Returns:
            List of extracted keywords with scores and metadata
        """
        start_time = time.time()
        
        # Use options if provided
        if options:
            top_k = options.top_k
            min_confidence = options.min_confidence
            include_entities = options.include_entities
            include_concepts = options.include_concepts
            enable_clustering = options.enable_clustering
        
        # Check cache
        text_hash = hashlib.md5(text.encode()).hexdigest()
        cache_key = f"{text_hash}:{top_k}:{min_confidence}:{include_entities}:{include_concepts}"
        
        if cache_key in self.extraction_cache:
            self.metrics["cache_hits"] += 1
            return self.extraction_cache[cache_key]
        
        # Process text
        doc = self.nlp(text)
        
        # Extract candidates
        candidates = []
        
        if include_entities:
            entities = self._extract_entities(doc)
            candidates.extend(entities)
        
        if include_concepts:
            concepts = self._extract_concepts(doc)
            candidates.extend(concepts)
        
        # Generate embeddings for semantic analysis
        candidate_texts = [c["text"] for c in candidates]
        embeddings = await self._get_embeddings(candidate_texts)
        
        # Calculate semantic scores
        keywords = []
        for i, candidate in enumerate(candidates):
            embedding = embeddings[i]
            
            # Calculate multi-factor score
            score = self._calculate_semantic_score(
                candidate, embedding, doc, len(candidates)
            )
            
            if score >= min_confidence:
                keyword = Keyword(
                    text=candidate["text"],
                    score=score,
                    type=candidate["type"],
                    count=candidate["count"],
                    confidence=min(score + 0.1, 1.0),
                    positions=candidate["positions"],
                    metadata=candidate.get("metadata", {})
                )
                keywords.append(keyword)
        
        # Sort by score and apply top_k
        keywords.sort(key=lambda x: x.score, reverse=True)
        keywords = keywords[:top_k]
        
        # Enable clustering if requested
        if enable_clustering and len(keywords) > 1:
            keyword_embeddings = np.array([embeddings[i] for i in range(len(keywords))])
            clusters = self._perform_clustering(keyword_embeddings)
            
            for i, keyword in enumerate(keywords):
                keyword.semantic_cluster = int(clusters[i])
        
        # Cache results
        if len(self.extraction_cache) < self.cache_size:
            self.extraction_cache[cache_key] = keywords
        
        # Update metrics
        processing_time = time.time() - start_time
        self.metrics["extractions_performed"] += 1
        self.metrics["average_processing_time"] = (
            (self.metrics["average_processing_time"] * (self.metrics["extractions_performed"] - 1) + processing_time) /
            self.metrics["extractions_performed"]
        )
        
        return keywords
    
    def _extract_entities(self, doc) -> List[Dict[str, Any]]:
        """Extract named entities from spaCy document."""
        entities = []
        
        for ent in doc.ents:
            # Filter out low-quality entities
            if len(ent.text.strip()) < 2 or ent.label_ in ["CARDINAL", "ORDINAL", "DATE"]:
                continue
            
            entity = {
                "text": ent.text.strip(),
                "type": "entity",
                "subtype": ent.label_,
                "count": 1,
                "positions": [{"start": ent.start_char, "end": ent.end_char}],
                "metadata": {"spacy_label": ent.label_}
            }
            entities.append(entity)
        
        return entities
    
    def _extract_concepts(self, doc) -> List[Dict[str, Any]]:
        """Extract conceptual keywords from spaCy document."""
        concepts = []
        
        # Extract noun phrases
        for chunk in doc.noun_chunks:
            if len(chunk.text.strip()) < 3:
                continue
            
            # Filter out stop words and generic phrases
            if chunk.root.text.lower() in ["time", "way", "day", "thing", "people", "man", "woman"]:
                continue
            
            concept = {
                "text": chunk.text.strip(),
                "type": "concept",
                "subtype": "noun_phrase",
                "count": 1,
                "positions": [{"start": chunk.start_char, "end": chunk.end_char}],
                "metadata": {"pos": chunk.root.pos_}
            }
            concepts.append(concept)
        
        return concepts
    
    async def _get_embeddings(self, texts: List[str]) -> np.ndarray:
        """Get embeddings for text with caching."""
        uncached_texts = []
        uncached_indices = []
        embeddings = np.zeros((len(texts), self.model.get_sentence_embedding_dimension()))
        
        # Check cache
        for i, text in enumerate(texts):
            if text in self.embedding_cache:
                embeddings[i] = self.embedding_cache[text]
            else:
                uncached_texts.append(text)
                uncached_indices.append(i)
        
        # Generate embeddings for uncached texts
        if uncached_texts:
            new_embeddings = self.model.encode(uncached_texts)
            
            for i, idx in enumerate(uncached_indices):
                embedding = new_embeddings[i]
                embeddings[idx] = embedding
                
                # Cache if within size limit
                if len(self.embedding_cache) < self.cache_size:
                    self.embedding_cache[uncached_texts[i]] = embedding
        
        return embeddings
    
    def _calculate_semantic_score(
        self,
        candidate: Dict[str, Any],
        embedding: np.ndarray,
        doc,
        total_candidates: int
    ) -> float:
        """Calculate semantic score for a candidate keyword."""
        score = 0.0
        
        # Base score from candidate properties
        if candidate["type"] == "entity":
            score += 0.3  # Entities get higher base score
        else:
            score += 0.2
        
        # Length bonus (prefer medium-length terms)
        text_len = len(candidate["text"])
        if 3 <= text_len <= 20:
            score += 0.2
        elif text_len > 20:
            score += 0.1
        
        # Position bonus (earlier mentions get higher score)
        if candidate["positions"]:
            first_pos = candidate["positions"][0]["start"]
            pos_score = 1.0 - (first_pos / len(doc.text))
            score += pos_score * 0.2
        
        # Frequency normalization (avoid over-scoring frequent terms)
        freq_norm = 1.0 / (1.0 + np.log(candidate["count"]))
        score += freq_norm * 0.1
        
        # Embedding quality score (based on embedding magnitude)
        embedding_norm = np.linalg.norm(embedding)
        embedding_score = min(embedding_norm / 10.0, 1.0)
        score += embedding_score * 0.2
        
        return min(score, 1.0)
    
    def _perform_clustering(self, embeddings: np.ndarray, eps: float = 0.3) -> np.ndarray:
        """Perform semantic clustering on embeddings."""
        from sklearn.cluster import DBSCAN
        
        # Calculate similarity matrix
        similarity_matrix = np.dot(embeddings, embeddings.T)
        
        # Use DBSCAN for clustering
        clustering = DBSCAN(eps=eps, metric="precomputed", min_samples=1)
        distance_matrix = 1.0 - similarity_matrix
        clusters = clustering.fit_predict(distance_matrix)
        
        return clusters
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get performance metrics."""
        return self.metrics.copy()
    
    def clear_cache(self):
        """Clear all caches."""
        self.embedding_cache.clear()
        self.extraction_cache.clear()